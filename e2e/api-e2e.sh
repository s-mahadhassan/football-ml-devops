#!/usr/bin/env bash
# End-to-end tests for the running stack (local Docker Compose, CI, or the live EC2 host).
#
#   bash e2e/api-e2e.sh                                  # defaults: UI http://localhost, API http://localhost:8080
#   BASE_URL=http://<EC2_IP> API_URL=http://<EC2_IP>:8080 bash e2e/api-e2e.sh
#
# Every request goes through the browser path (nginx /api proxy -> PHP -> Python ML service),
# except the CORS checks, which call the PHP container directly. Exits non-zero on the first failed assertion.
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost}"
API_URL="${API_URL:-http://localhost:8080}"
ORIGIN="${CORS_TEST_ORIGIN:-http://localhost:4200}"
PAYLOAD_FILE="${PAYLOAD_FILE:-$(dirname "$0")/../ml-service/test_payload.json}"
EMAIL="e2e-$(date +%s)-$RANDOM@example.com"
PASSWORD="e2e-pass-123"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

PASS=0
pass() { PASS=$((PASS + 1)); printf '  \033[32mPASS\033[0m %s\n' "$1"; }
fail() { printf '  \033[31mFAIL\033[0m %s\n' "$1"; [ -f "$TMP/body" ] && head -c 600 "$TMP/body" && echo; exit 1; }

# request METHOD PATH [JSON_BODY] [TOKEN]  -> sets $STATUS, body in $TMP/body
request() {
  local method="$1" path="$2" body="${3:-}" token="${4:-}"
  local args=(-s -o "$TMP/body" -w '%{http_code}' -X "$method" "$BASE_URL$path" -H 'Accept: application/json')
  [ -n "$body" ] && args+=(-H 'Content-Type: application/json' --data-binary "$body")
  [ -n "$token" ] && args+=(-H "Authorization: Bearer $token")
  STATUS="$(curl "${args[@]}")"
}
expect_status() { [ "$STATUS" = "$1" ] && pass "$2 (HTTP $STATUS)" || fail "$2: expected HTTP $1, got $STATUS"; }
expect_body() { grep -q -- "$1" "$TMP/body" && pass "$2" || fail "$2: body does not contain $1"; }
json_field() { sed -n "s/.*\"$1\":\"\{0,1\}\([^\",}]*\).*/\1/p" "$TMP/body" | head -n1; }

echo "== Frontend =="
STATUS="$(curl -s -o "$TMP/body" -w '%{http_code}' "$BASE_URL/")"
expect_status 200 "Angular UI is served by nginx"
expect_body "<app-root" "index.html contains the Angular root"

echo "== Health (PHP + SQLite + ML service) =="
request GET /api/health
expect_status 200 "GET /api/health"
expect_body '"service":"backend-php"' "health is answered by the PHP backend"
expect_body '"database":"ok"' "SQLite database is reachable"
expect_body '"model_version"' "ML service reports its model version through PHP"

echo "== User registration / login =="
request POST /api/auth/register "{\"name\":\"E2E Coach\",\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}"
expect_status 201 "register a new user"
request POST /api/auth/register "{\"name\":\"E2E Coach\",\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}"
expect_status 409 "duplicate registration is rejected"
request POST /api/auth/register '{"name":"","email":"bad","password":"1"}'
expect_status 422 "invalid registration is rejected"
request POST /api/auth/login "{\"email\":\"$EMAIL\",\"password\":\"wrong-password\"}"
expect_status 401 "wrong password is rejected"
request POST /api/auth/login "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}"
expect_status 200 "login"
TOKEN="$(json_field token)"
[ ${#TOKEN} -eq 64 ] && pass "login returns a 64-char bearer token" || fail "no token in login response"
request GET /api/auth/me "" "$TOKEN"
expect_status 200 "GET /api/auth/me with token"
expect_body "\"email\":\"$EMAIL\"" "me returns the signed-in user"
request GET /api/auth/me
expect_status 401 "GET /api/auth/me without token"

echo "== Catalog: model schema, clubs, squad details, market =="
request GET /api/schema
expect_status 200 "GET /api/schema"
expect_body '"fields"' "schema lists model input fields"
request GET /api/model-info
expect_status 200 "GET /api/model-info"
request GET "/api/scouting/clubs?q=arsenal"
expect_status 200 "club catalog search"
expect_body '"players"' "club search returns clubs with player counts"
request GET /api/scouting/clubs/11
expect_status 200 "club details (squad overview)"
expect_body '"gaps"' "squad details include gap analysis"
request GET /api/scouting/clubs/999999999
expect_status 404 "unknown club is 404"
request GET "/api/scouting/market?availability=free&group=Defender&limit=3"
expect_status 200 "free-agent market listing"
expect_body '"profile_url"' "market listing returns player records"
PLAYER_ID="$(sed -n 's/.*"players":\[{[^}]*"id":\([0-9]*\).*/\1/p' "$TMP/body")"
[ -n "$PLAYER_ID" ] && pass "picked market player $PLAYER_ID" || fail "no player id in market listing"
request GET "/api/scouting/players/$PLAYER_ID/replacements?availability=any"
expect_status 200 "player replacements (similarity search)"

echo "== Research inference through PHP -> Python =="
PAYLOAD="$(tr -d '\n\r' < "$PAYLOAD_FILE")"
request POST /api/predict "$PAYLOAD"
expect_status 200 "anonymous prediction"
expect_body '"predicted_class"' "prediction contains the predicted class"
expect_body '"explanation"' "prediction contains the per-input explanation"
expect_body '"saved":false' "anonymous prediction is not stored"
request POST /api/predict '{"age": 99}'
expect_status 400 "invalid model input is rejected"
request POST /api/predict 'not-json'
expect_status 400 "non-JSON body is rejected"

echo "== Result submission: prediction history and transfer shortlist =="
request POST /api/predict "$PAYLOAD" "$TOKEN"
expect_status 200 "signed-in prediction"
expect_body '"saved":true' "signed-in prediction is stored"
PRED_ID="$(json_field prediction_id)"
request GET /api/predictions "" "$TOKEN"
expect_status 200 "prediction history"
expect_body "\"id\":$PRED_ID" "history contains the stored prediction"
request GET "/api/predictions/$PRED_ID" "" "$TOKEN"
expect_status 200 "prediction details"
expect_body '"result"' "details include the full model result"
request GET /api/predictions
expect_status 401 "history requires authentication"

request POST /api/shortlist "{\"player_id\":$PLAYER_ID,\"player_name\":\"E2E Target\",\"club\":null,\"position\":\"Centre-Back\",\"note\":\"e2e\"}" "$TOKEN"
expect_status 201 "add player to shortlist"
ENTRY_ID="$(json_field id)"
request POST /api/shortlist "{\"player_id\":$PLAYER_ID,\"player_name\":\"E2E Target\"}" "$TOKEN"
expect_status 409 "duplicate shortlist entry is rejected"
request GET /api/shortlist "" "$TOKEN"
expect_status 200 "list shortlist"
expect_body '"player_name":"E2E Target"' "shortlist contains the player"
request DELETE "/api/shortlist/$ENTRY_ID" "" "$TOKEN"
expect_status 204 "remove shortlist entry"

request POST /api/auth/logout "" "$TOKEN"
expect_status 204 "logout"
request GET /api/auth/me "" "$TOKEN"
expect_status 401 "token is revoked after logout"

echo "== CORS on the PHP API (direct, cross-origin) =="
HDRS="$(curl -s -o /dev/null -D - -X OPTIONS "$API_URL/api/predict" -H "Origin: $ORIGIN" -H 'Access-Control-Request-Method: POST')"
echo "$HDRS" | grep -qi "access-control-allow-origin: $ORIGIN" && pass "preflight allows $ORIGIN" || fail "CORS preflight missing allow-origin"
HDRS="$(curl -s -o /dev/null -D - "$API_URL/api/health" -H 'Origin: http://evil.example')"
echo "$HDRS" | grep -qi "access-control-allow-origin" && fail "unknown origin must not be allowed" || pass "unknown origin is not allowed"

echo
echo "All $PASS end-to-end assertions passed."
