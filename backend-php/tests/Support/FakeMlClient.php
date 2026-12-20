<?php

declare(strict_types=1);

namespace App\Tests\Support;

use App\Service\MlClient;
use App\Service\MlResponse;
use App\Service\MlUnavailableException;

/** In-memory stand-in for the Python ML service, so PHPUnit runs without Docker. */
final class FakeMlClient implements MlClient
{
    /** @var list<array{string, string, array<string, string>, array<string, mixed>|null}> */
    public array $calls = [];
    public bool $down = false;

    public function request(string $method, string $path, array $query = [], ?array $body = null): MlResponse
    {
        $this->calls[] = [$method, $path, $query, $body];
        if ($this->down) {
            throw new MlUnavailableException('fake ML service is down');
        }

        return match (true) {
            $path === '/health' => new MlResponse(200, ['status' => 'ok', 'model_version' => 'test']),
            $path === '/schema' => new MlResponse(200, ['fields' => [['name' => 'age']]]),
            $path === '/predict' && !isset($body['age']) => new MlResponse(400, ['error' => 'Missing field(s): age']),
            $path === '/predict' => new MlResponse(200, [
                'predicted_class' => 'Defender',
                'prediction' => 'Defender',
                'confidence' => 0.42,
                'class_probabilities' => ['Attack' => 0.2, 'Defender' => 0.42, 'Goalkeeper' => 0.1, 'Midfield' => 0.28],
                'model_version' => 'test',
            ]),
            $path === '/scouting/clubs/404' => new MlResponse(404, ['error' => 'No current players listed for club 404']),
            str_starts_with($path, '/scouting/') => new MlResponse(200, ['path' => $path, 'query' => $query]),
            default => new MlResponse(404, ['error' => 'unknown']),
        };
    }
}
