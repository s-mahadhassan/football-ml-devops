<?php

declare(strict_types=1);

namespace App\Controller;

use App\Http\Request;
use App\Http\Response;
use App\Service\AuthService;
use App\Service\MlClient;
use App\Service\PredictionRepository;

/** Orchestrates research-model inference and stores results for signed-in users. */
final class PredictionController
{
    public function __construct(
        private readonly MlClient $ml,
        private readonly AuthService $auth,
        private readonly PredictionRepository $predictions,
    ) {
    }

    public function predict(Request $request): Response
    {
        $input = $request->json();
        if ($input === null) {
            return Response::error('Request body must be a JSON object of player features', 400);
        }
        if (isset($input['features']) && is_array($input['features']) && count($input) === 1) {
            /** @var array<string, mixed> $input */
            $input = $input['features'];
        }

        $res = $this->ml->request('POST', '/predict', [], $input);
        if (!$res->ok()) {
            return Response::json($res->data, $res->status);
        }

        $result = $res->data;
        $user = $this->auth->userFromRequest($request);
        $result['saved'] = false;
        if ($user !== null) {
            $result['prediction_id'] = $this->predictions->save($user['id'], $input, $res->data);
            $result['saved'] = true;
        }
        $result['served_by'] = 'backend-php';

        return Response::json($result);
    }

    public function history(Request $request): Response
    {
        $user = $this->auth->userFromRequest($request);
        if ($user === null) {
            return Response::error('Authentication required', 401);
        }
        $limit = (int) ($request->query['limit'] ?? 50);

        return Response::json(['predictions' => $this->predictions->listForUser($user['id'], $limit)]);
    }

    /** @param array<string, string> $params */
    public function show(Request $request, array $params): Response
    {
        $user = $this->auth->userFromRequest($request);
        if ($user === null) {
            return Response::error('Authentication required', 401);
        }
        $item = $this->predictions->findForUser($user['id'], (int) $params['id']);

        return $item === null ? Response::error('Prediction not found', 404) : Response::json($item);
    }
}
