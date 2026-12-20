<?php

declare(strict_types=1);

namespace App\Service;

use RuntimeException;

final class ValidationException extends RuntimeException
{
    /** @param array<string, string> $fields */
    public function __construct(string $message, public readonly array $fields = [], public readonly int $status = 422)
    {
        parent::__construct($message);
    }
}
