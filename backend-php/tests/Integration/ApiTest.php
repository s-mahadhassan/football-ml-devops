<?php

declare(strict_types=1);

namespace App\Tests\Integration;

use App\Tests\Support\ApiTestCase;

/** Full HTTP-kernel tests: routing, auth, ML orchestration, persistence, CORS (ML service faked). */
final class ApiTest extends ApiTestCase
{
    public function testHealthReportsDependencies(): void
    {
        $res = $this->call('GET', '/api/health');
        self::assertSame(200, $res->status);
        self::assertSame('ok', $res->decoded()['status']);
        self::assertSame('backend-php', $res->decoded()['service']);

        $this->ml->down = true;
        $res = $this->call('GET', '/api/health');
        self::assertSame(503, $res->status);
        self::assertSame('degraded', $res->decoded()['status']);
    }

    public function testRegisterLoginMeLogout(): void
    {
        $token = $this->registerUser();

        $me = $this->call('GET', '/api/auth/me', null, $token);
        self::assertSame(200, $me->status);
        self::assertSame('coach@example.com', $me->decoded()['user']['email']);

        self::assertSame(401, $this->call('POST', '/api/auth/login', ['email' => 'coach@example.com', 'password' => 'nope'])->status);
        $login = $this->call('POST', '/api/auth/login', ['email' => 'coach@example.com', 'password' => 'secret123']);
        self::assertSame(200, $login->status);

        self::assertSame(204, $this->call('POST', '/api/auth/logout', null, $token)->status);
        self::assertSame(401, $this->call('GET', '/api/auth/me', null, $token)->status);
    }

    public function testRegistrationValidation(): void
    {
        $res = $this->call('POST', '/api/auth/register', ['name' => 'X', 'email' => 'bad', 'password' => '1']);
        self::assertSame(422, $res->status);
        self::assertArrayHasKey('email', $res->decoded()['fields']);

        $this->registerUser('dup@example.com');
        $res = $this->call('POST', '/api/auth/register', ['name' => 'Y', 'email' => 'dup@example.com', 'password' => 'secret123']);
        self::assertSame(409, $res->status);
    }

    public function testAnonymousPredictionIsForwardedButNotSaved(): void
    {
        $res = $this->call('POST', '/api/predict', ['age' => 24, 'foot' => 'left']);

        self::assertSame(200, $res->status);
        self::assertSame('Defender', $res->decoded()['predicted_class']);
        self::assertFalse($res->decoded()['saved']);
        self::assertSame('backend-php', $res->decoded()['served_by']);
        self::assertSame(['POST', '/predict', [], ['age' => 24, 'foot' => 'left']], $this->ml->calls[0]);
    }

    public function testSignedInPredictionIsStoredInHistory(): void
    {
        $token = $this->registerUser();
        $res = $this->call('POST', '/api/predict', ['features' => ['age' => 30]], $token);
        self::assertSame(200, $res->status);
        self::assertTrue($res->decoded()['saved']);
        $id = $res->decoded()['prediction_id'];

        $history = $this->call('GET', '/api/predictions', null, $token)->decoded()['predictions'];
        self::assertCount(1, $history);
        self::assertSame('Defender', $history[0]['predicted_class']);
        self::assertSame(['age' => 30], $history[0]['input']);

        $detail = $this->call('GET', "/api/predictions/$id", null, $token);
        self::assertSame(200, $detail->status);
        self::assertSame(0.42, $detail->decoded()['result']['confidence']);

        // Another user cannot read it.
        $other = $this->registerUser('other@example.com');
        self::assertSame(404, $this->call('GET', "/api/predictions/$id", null, $other)->status);
        self::assertSame(401, $this->call('GET', '/api/predictions')->status);
    }

    public function testInvalidPredictionInputs(): void
    {
        self::assertSame(400, $this->call('POST', '/api/predict')->status);
        $res = $this->call('POST', '/api/predict', ['height' => 180]);
        self::assertSame(400, $res->status);
        self::assertStringContainsString('age', $res->decoded()['error']);
    }

    public function testMlOutageIsMappedTo502(): void
    {
        $this->ml->down = true;
        $res = $this->call('POST', '/api/predict', ['age' => 24]);
        self::assertSame(502, $res->status);
    }

    public function testScoutingCatalogIsProxied(): void
    {
        $res = $this->call('GET', '/api/scouting/market?availability=free&group=Defender');
        self::assertSame(200, $res->status);
        self::assertSame('/scouting/market', $res->decoded()['path']);
        self::assertSame(['availability' => 'free', 'group' => 'Defender'], $res->decoded()['query']);

        self::assertSame('/scouting/clubs/11', $this->call('GET', '/api/scouting/clubs/11')->decoded()['path']);
        self::assertSame(404, $this->call('GET', '/api/scouting/clubs/404')->status);
        self::assertSame(
            '/scouting/players/7/replacements',
            $this->call('GET', '/api/scouting/players/7/replacements?availability=free')->decoded()['path'],
        );
    }

    public function testShortlistLifecycle(): void
    {
        $token = $this->registerUser();
        self::assertSame(401, $this->call('GET', '/api/shortlist')->status);

        $entry = ['player_id' => 123, 'player_name' => 'Test Player', 'club' => 'FC Test', 'position' => 'Centre-Back', 'note' => 'Free agent'];
        $created = $this->call('POST', '/api/shortlist', $entry, $token);
        self::assertSame(201, $created->status, $created->body);
        $id = $created->decoded()['id'];

        self::assertSame(409, $this->call('POST', '/api/shortlist', $entry, $token)->status);
        self::assertSame(422, $this->call('POST', '/api/shortlist', ['player_id' => 'x'], $token)->status);

        $list = $this->call('GET', '/api/shortlist', null, $token)->decoded()['shortlist'];
        self::assertCount(1, $list);
        self::assertSame('Test Player', $list[0]['player_name']);

        self::assertSame(204, $this->call('DELETE', "/api/shortlist/$id", null, $token)->status);
        self::assertSame(404, $this->call('DELETE', "/api/shortlist/$id", null, $token)->status);
    }

    public function testCorsAllowListAndPreflight(): void
    {
        $preflight = $this->call('OPTIONS', '/api/predict', null, null, ['origin' => 'http://localhost:4200']);
        self::assertSame(204, $preflight->status);
        self::assertSame('http://localhost:4200', $preflight->headers['Access-Control-Allow-Origin']);
        self::assertStringContainsString('Authorization', $preflight->headers['Access-Control-Allow-Headers']);

        $evil = $this->call('GET', '/api/health', null, null, ['origin' => 'http://evil.example']);
        self::assertArrayNotHasKey('Access-Control-Allow-Origin', $evil->headers);
    }

    public function testUnknownRoute(): void
    {
        self::assertSame(404, $this->call('GET', '/api/does-not-exist')->status);
        self::assertSame(405, $this->call('DELETE', '/api/predict')->status);
    }
}
