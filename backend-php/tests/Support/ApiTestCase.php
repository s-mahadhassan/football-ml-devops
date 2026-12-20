<?php

declare(strict_types=1);

namespace App\Tests\Support;

use App\App;
use App\Config;
use App\Database;
use App\Http\Request;
use App\Http\Response;
use PHPUnit\Framework\TestCase;

abstract class ApiTestCase extends TestCase
{
    protected FakeMlClient $ml;
    protected App $app;

    protected function setUp(): void
    {
        $this->ml = new FakeMlClient();
        $config = new Config('http://fake-ml', ':memory:', ['http://localhost:4200'], 1, 'test');
        $this->app = new App($config, Database::connect(':memory:'), $this->ml);
    }

    /**
     * @param array<string, mixed>|null $json
     * @param array<string, string> $headers
     */
    protected function call(string $method, string $uri, ?array $json = null, ?string $token = null, array $headers = []): Response
    {
        $parts = parse_url($uri);
        $query = [];
        parse_str($parts['query'] ?? '', $query);
        if ($token !== null) {
            $headers['authorization'] = 'Bearer ' . $token;
        }
        /** @var array<string, string> $query */
        return $this->app->handle(new Request(
            $method,
            $parts['path'] ?? '/',
            $query,
            $json === null ? '' : (string) json_encode($json),
            $headers,
        ));
    }

    protected function registerUser(string $email = 'coach@example.com'): string
    {
        $res = $this->call('POST', '/api/auth/register', ['name' => 'Coach', 'email' => $email, 'password' => 'secret123']);
        self::assertSame(201, $res->status, $res->body);
        $token = $res->decoded()['token'] ?? null;
        self::assertIsString($token);

        return $token;
    }
}
