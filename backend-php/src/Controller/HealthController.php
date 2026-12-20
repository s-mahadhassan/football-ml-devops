<?php

declare(strict_types=1);

namespace App\Controller;

use App\Http\Request;
use App\Http\Response;
use App\Service\MlClient;
use App\Service\MlUnavailableException;
use PDO;
use Throwable;

final class HealthController
{
    public function __construct(private readonly PDO $pdo, private readonly MlClient $ml, private readonly string $version)
    {
    }

    /** Liveness of the PHP tier plus readiness of its dependencies (SQLite, ML service). */
    public function health(Request $request): Response
    {
        try {
            $this->pdo->query('SELECT 1');
            $database = 'ok';
        } catch (Throwable) {
            $database = 'error';
        }

        try {
            $res = $this->ml->request('GET', '/health');
            $ml = $res->ok() ? $res->data : ['status' => 'error', 'http_status' => $res->status];
        } catch (MlUnavailableException) {
            $ml = ['status' => 'unreachable'];
        }

        $healthy = $database === 'ok' && ($ml['status'] ?? null) === 'ok';

        return Response::json([
            'status' => $healthy ? 'ok' : 'degraded',
            'service' => 'backend-php',
            'version' => $this->version,
            'php_version' => PHP_VERSION,
            'database' => $database,
            'ml_service' => $ml,
        ], $healthy ? 200 : 503);
    }
}
