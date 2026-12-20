<?php

declare(strict_types=1);

namespace App\Http;

/** Minimal regex router: "/api/predictions/{id}" style patterns with numeric {params}. */
final class Router
{
    /** @var list<array{string, string, callable(Request, array<string, string>): Response}> */
    private array $routes = [];

    /** @param callable(Request, array<string, string>): Response $handler */
    public function add(string $method, string $pattern, callable $handler): void
    {
        $regex = '#^' . preg_replace('#\{(\w+)\}#', '(?P<$1>\d+)', rtrim($pattern, '/')) . '/?$#';
        $this->routes[] = [$method, $regex, $handler];
    }

    public function dispatch(Request $request): Response
    {
        $pathMatched = false;
        foreach ($this->routes as [$method, $regex, $handler]) {
            if (preg_match($regex, $request->path, $m) !== 1) {
                continue;
            }
            $pathMatched = true;
            if ($method !== $request->method) {
                continue;
            }
            $params = [];
            foreach ($m as $key => $value) {
                if (is_string($key)) {
                    $params[$key] = $value;
                }
            }

            return $handler($request, $params);
        }

        return $pathMatched
            ? Response::error('Method not allowed', 405)
            : Response::error('Not found: ' . $request->path, 404);
    }
}
