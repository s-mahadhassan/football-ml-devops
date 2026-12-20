<?php

declare(strict_types=1);

namespace App;

use App\Controller\AuthController;
use App\Controller\CatalogController;
use App\Controller\HealthController;
use App\Controller\PredictionController;
use App\Controller\ShortlistController;
use App\Http\Request;
use App\Http\Response;
use App\Http\Router;
use App\Service\AuthService;
use App\Service\HttpMlClient;
use App\Service\MlClient;
use App\Service\MlUnavailableException;
use App\Service\PredictionRepository;
use App\Service\ShortlistRepository;
use App\Service\ValidationException;
use PDO;
use Throwable;

/**
 * HTTP kernel: routing, CORS and error mapping.
 *
 * Public REST API (all JSON, prefix /api):
 *   GET  /health                              PHP + SQLite + ML service status
 *   POST /auth/register | /auth/login         -> {user, token}
 *   GET  /auth/me      POST /auth/logout      (Bearer token)
 *   GET  /schema  /model-info                 research model input schema + metrics
 *   POST /predict                             inference via the Python ML service (saved when signed in)
 *   GET  /predictions  /predictions/{id}      signed-in user's prediction history
 *   GET  /scouting/meta|clubs|clubs/{id}|market|players/{id}/replacements   scouting catalog
 *   GET|POST /shortlist   DELETE /shortlist/{id}                            transfer shortlist
 */
final class App
{
    private Router $router;

    public function __construct(private readonly Config $config, PDO $pdo, ?MlClient $ml = null)
    {
        $ml ??= new HttpMlClient($config->mlServiceUrl);
        $auth = new AuthService($pdo, $config->sessionTtlHours);

        $health = new HealthController($pdo, $ml, $config->appVersion);
        $authC = new AuthController($auth);
        $catalog = new CatalogController($ml);
        $predict = new PredictionController($ml, $auth, new PredictionRepository($pdo));
        $shortlist = new ShortlistController($auth, new ShortlistRepository($pdo));

        $r = new Router();
        $r->add('GET', '/api/health', $health->health(...));
        $r->add('POST', '/api/auth/register', $authC->register(...));
        $r->add('POST', '/api/auth/login', $authC->login(...));
        $r->add('GET', '/api/auth/me', $authC->me(...));
        $r->add('POST', '/api/auth/logout', $authC->logout(...));
        $r->add('GET', '/api/schema', $catalog->schema(...));
        $r->add('GET', '/api/model-info', $catalog->modelInfo(...));
        $r->add('GET', '/api/scouting/meta', $catalog->scoutingMeta(...));
        $r->add('GET', '/api/scouting/clubs', $catalog->clubs(...));
        $r->add('GET', '/api/scouting/clubs/{id}', $catalog->club(...));
        $r->add('GET', '/api/scouting/market', $catalog->market(...));
        $r->add('GET', '/api/scouting/players/{id}/replacements', $catalog->replacements(...));
        $r->add('POST', '/api/predict', $predict->predict(...));
        $r->add('GET', '/api/predictions', $predict->history(...));
        $r->add('GET', '/api/predictions/{id}', $predict->show(...));
        $r->add('GET', '/api/shortlist', $shortlist->list(...));
        $r->add('POST', '/api/shortlist', $shortlist->add(...));
        $r->add('DELETE', '/api/shortlist/{id}', $shortlist->remove(...));
        $this->router = $r;
    }

    public function handle(Request $request): Response
    {
        if ($request->method === 'OPTIONS') {
            return $this->withCors($request, Response::noContent());
        }

        try {
            $response = $this->router->dispatch($request);
        } catch (ValidationException $e) {
            $response = Response::error($e->getMessage(), $e->status, ['fields' => $e->fields]);
        } catch (MlUnavailableException $e) {
            error_log($e->getMessage());
            $response = Response::error('Research model service is unavailable', 502);
        } catch (Throwable $e) {
            error_log((string) $e);
            $response = Response::error('Internal server error', 500);
        }

        return $this->withCors($request, $response);
    }

    /** Echo the Origin back only when it is on the CORS_ORIGINS allow-list. */
    private function withCors(Request $request, Response $response): Response
    {
        $origin = $request->header('origin');
        if ($origin === null || !in_array($origin, $this->config->corsOrigins, true)) {
            return $response;
        }

        return $response
            ->withHeader('Access-Control-Allow-Origin', $origin)
            ->withHeader('Vary', 'Origin')
            ->withHeader('Access-Control-Allow-Methods', 'GET, POST, DELETE, OPTIONS')
            ->withHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization')
            ->withHeader('Access-Control-Max-Age', '600');
    }
}
