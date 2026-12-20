<?php

declare(strict_types=1);

namespace App;

/** Runtime configuration, read only from environment variables (see .env.example). */
final class Config
{
    /** @param list<string> $corsOrigins */
    public function __construct(
        public readonly string $mlServiceUrl,
        public readonly string $dbPath,
        public readonly array $corsOrigins,
        public readonly int $sessionTtlHours,
        public readonly string $appVersion,
    ) {
    }

    public static function fromEnv(): self
    {
        $env = static function (string $key, string $default): string {
            $value = getenv($key);

            return $value !== false && $value !== '' ? $value : $default;
        };

        return new self(
            rtrim($env('ML_SERVICE_URL', 'http://ml-service:5000'), '/'),
            $env('DB_PATH', __DIR__ . '/../var/app.sqlite'),
            array_values(array_filter(array_map('trim', explode(',', $env('CORS_ORIGINS', 'http://localhost:4200'))))),
            max(1, (int) $env('SESSION_TTL_HOURS', '168')),
            $env('APP_VERSION', '1.0.0'),
        );
    }
}
