<?php

declare(strict_types=1);

namespace App\Controller;

use App\Http\Request;
use App\Http\Response;
use App\Service\MlClient;

/**
 * Read-only catalog: model schema/report and the scouting catalog (clubs, squads, market,
 * replacements). The PHP tier owns the public API contract; the Python service owns the data.
 */
final class CatalogController
{
    public function __construct(private readonly MlClient $ml)
    {
    }

    public function schema(Request $request): Response
    {
        return $this->forward('/schema');
    }

    public function modelInfo(Request $request): Response
    {
        return $this->forward('/model-info');
    }

    public function scoutingMeta(Request $request): Response
    {
        return $this->forward('/scouting/meta');
    }

    public function clubs(Request $request): Response
    {
        return $this->forward('/scouting/clubs', ['q' => $request->query['q'] ?? '']);
    }

    /** @param array<string, string> $params */
    public function club(Request $request, array $params): Response
    {
        return $this->forward('/scouting/clubs/' . (int) $params['id']);
    }

    public function market(Request $request): Response
    {
        return $this->forward('/scouting/market', $request->query);
    }

    /** @param array<string, string> $params */
    public function replacements(Request $request, array $params): Response
    {
        return $this->forward(
            '/scouting/players/' . (int) $params['id'] . '/replacements',
            ['availability' => $request->query['availability'] ?? 'any'],
        );
    }

    /** @param array<string, string> $query */
    private function forward(string $path, array $query = []): Response
    {
        $res = $this->ml->request('GET', $path, $query);

        return Response::json($res->data, $res->status);
    }
}
