<?php

declare(strict_types=1);

namespace App\Controller;

use App\Http\Request;
use App\Http\Response;
use App\Service\AuthService;
use App\Service\ShortlistRepository;

final class ShortlistController
{
    public function __construct(private readonly AuthService $auth, private readonly ShortlistRepository $shortlist)
    {
    }

    public function list(Request $request): Response
    {
        $user = $this->auth->userFromRequest($request);
        if ($user === null) {
            return Response::error('Authentication required', 401);
        }

        return Response::json(['shortlist' => $this->shortlist->listForUser($user['id'])]);
    }

    public function add(Request $request): Response
    {
        $user = $this->auth->userFromRequest($request);
        if ($user === null) {
            return Response::error('Authentication required', 401);
        }

        return Response::json($this->shortlist->add($user['id'], $request->json() ?? []), 201);
    }

    /** @param array<string, string> $params */
    public function remove(Request $request, array $params): Response
    {
        $user = $this->auth->userFromRequest($request);
        if ($user === null) {
            return Response::error('Authentication required', 401);
        }

        return $this->shortlist->remove($user['id'], (int) $params['id'])
            ? Response::noContent()
            : Response::error('Shortlist entry not found', 404);
    }
}
