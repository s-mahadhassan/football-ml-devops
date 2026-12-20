<?php

declare(strict_types=1);

namespace App\Service;

/** Talks to the Python research model (Flask ML microservice) over the Docker network. */
interface MlClient
{
    /**
     * @param array<string, string> $query
     * @param array<string, mixed>|null $body JSON body for POST requests
     * @throws MlUnavailableException when the ML service cannot be reached
     */
    public function request(string $method, string $path, array $query = [], ?array $body = null): MlResponse;
}
