<?php

declare(strict_types=1);

namespace App\Controller;

use App\Http\Request;
use App\Http\Response;
use App\Service\AuthService;

final class AuthController
{
    public function __construct(private readonly AuthService $auth)
    {
    }

    public function register(Request $request): Response
    {
        $data = $request->json() ?? [];
        $result = $this->auth->register(
            is_string($data['name'] ?? null) ? $data['name'] : '',
            is_string($data['email'] ?? null) ? $data['email'] : '',
            is_string($data['password'] ?? null) ? $data['password'] : '',
        );

        return Response::json($result, 201);
    }

    public function login(Request $request): Response
    {
        $data = $request->json() ?? [];
        $result = $this->auth->login(
            is_string($data['email'] ?? null) ? $data['email'] : '',
            is_string($data['password'] ?? null) ? $data['password'] : '',
        );

        return $result === null ? Response::error('Invalid email or password', 401) : Response::json($result);
    }

    public function me(Request $request): Response
    {
        $user = $this->auth->userFromRequest($request);

        return $user === null ? Response::error('Authentication required', 401) : Response::json(['user' => $user]);
    }

    public function logout(Request $request): Response
    {
        $this->auth->logout($request);

        return Response::noContent();
    }
}
