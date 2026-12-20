<?php

declare(strict_types=1);

namespace App\Service;

use PDO;

/** Prediction history: every authenticated /api/predict call is stored with its full result. */
final class PredictionRepository
{
    public function __construct(private readonly PDO $pdo)
    {
    }

    /**
     * @param array<string, mixed> $input
     * @param array<mixed> $result
     */
    public function save(int $userId, array $input, array $result): int
    {
        $stmt = $this->pdo->prepare(
            'INSERT INTO predictions (user_id, input_json, predicted_class, confidence, model_version, result_json, created_at)
             VALUES (?, ?, ?, ?, ?, ?, ?)'
        );
        $stmt->execute([
            $userId,
            json_encode($input, JSON_PRESERVE_ZERO_FRACTION),
            (string) ($result['predicted_class'] ?? 'unknown'),
            is_numeric($result['confidence'] ?? null) ? (float) $result['confidence'] : 0.0,
            (string) ($result['model_version'] ?? 'unknown'),
            json_encode($result, JSON_PRESERVE_ZERO_FRACTION),
            gmdate('c'),
        ]);

        return (int) $this->pdo->lastInsertId();
    }

    /** @return list<array<string, mixed>> newest first, without the bulky result payload */
    public function listForUser(int $userId, int $limit = 50): array
    {
        $stmt = $this->pdo->prepare(
            'SELECT id, input_json, predicted_class, confidence, model_version, created_at
             FROM predictions WHERE user_id = ? ORDER BY id DESC LIMIT ?'
        );
        $stmt->bindValue(1, $userId, PDO::PARAM_INT);
        $stmt->bindValue(2, max(1, min($limit, 200)), PDO::PARAM_INT);
        $stmt->execute();

        return array_map(fn (array $row): array => $this->hydrate($row), $stmt->fetchAll());
    }

    /** @return array<string, mixed>|null */
    public function findForUser(int $userId, int $id): ?array
    {
        $stmt = $this->pdo->prepare('SELECT * FROM predictions WHERE id = ? AND user_id = ?');
        $stmt->execute([$id, $userId]);
        $row = $stmt->fetch();
        if (!is_array($row)) {
            return null;
        }
        $item = $this->hydrate($row);
        $item['result'] = json_decode((string) $row['result_json'], true);

        return $item;
    }

    /**
     * @param array<string, mixed> $row
     * @return array<string, mixed>
     */
    private function hydrate(array $row): array
    {
        return [
            'id' => (int) $row['id'],
            'input' => json_decode((string) $row['input_json'], true),
            'predicted_class' => (string) $row['predicted_class'],
            'confidence' => (float) $row['confidence'],
            'model_version' => (string) $row['model_version'],
            'created_at' => (string) $row['created_at'],
        ];
    }
}
