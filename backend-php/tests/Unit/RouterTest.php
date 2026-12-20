<?php

declare(strict_types=1);

namespace App\Tests\Unit;

use App\Http\Request;
use App\Http\Response;
use App\Http\Router;
use PHPUnit\Framework\TestCase;

final class RouterTest extends TestCase
{
    public function testMatchesNumericParameters(): void
    {
        $router = new Router();
        $router->add('GET', '/api/items/{id}', fn (Request $r, array $p): Response => Response::json(['id' => $p['id']]));

        $res = $router->dispatch(new Request('GET', '/api/items/42'));

        self::assertSame(200, $res->status);
        self::assertSame(['id' => '42'], $res->decoded());
    }

    public function testUnknownPathIs404AndWrongMethodIs405(): void
    {
        $router = new Router();
        $router->add('GET', '/api/items/{id}', fn (Request $r, array $p): Response => Response::json([]));

        self::assertSame(404, $router->dispatch(new Request('GET', '/api/nothing'))->status);
        self::assertSame(404, $router->dispatch(new Request('GET', '/api/items/abc'))->status);
        self::assertSame(405, $router->dispatch(new Request('POST', '/api/items/1'))->status);
    }

    public function testBearerTokenParsing(): void
    {
        $token = str_repeat('ab', 32);
        self::assertSame($token, (new Request('GET', '/', [], '', ['authorization' => "Bearer $token"]))->bearerToken());
        self::assertNull((new Request('GET', '/', [], '', ['authorization' => 'Bearer short']))->bearerToken());
        self::assertNull((new Request('GET', '/'))->bearerToken());
    }

    public function testJsonBodyMustBeAnObject(): void
    {
        self::assertSame(['a' => 1], (new Request('POST', '/', [], '{"a":1}'))->json());
        self::assertNull((new Request('POST', '/', [], '[1,2]'))->json());
        self::assertNull((new Request('POST', '/', [], 'not json'))->json());
        self::assertNull((new Request('POST', '/', [], ''))->json());
    }
}
