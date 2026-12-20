<?php

declare(strict_types=1);

namespace App\Service;

final class MlResponse
{
    /** @param array<mixed> $data */
    public function __construct(public readonly int $status, public readonly array $data)
    {
    }

    public function ok(): bool
    {
        return $this->status >= 200 && $this->status < 300;
    }
}
