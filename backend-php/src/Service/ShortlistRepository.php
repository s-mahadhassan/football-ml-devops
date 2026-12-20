<?php

declare(strict_types=1);

namespace App\Service;

use PDO;
use PDOException;

/** A user's transfer shortlist (players saved from the Squad Gap & Free-Agent Finder). */
final class ShortlistRepository
{
    public function __construct(private readonly PDO $pdo)
    {
    }

    /**
     * @param array<string, mixed> $data
     * @return array<string, mixed>
     * @throws ValidationException
     */
    public function add(int $userId, array $data): array
    {
        $playerId = $data['player_id'] ?? null;
        $name = is_string($data['player_name'] ?? null) ? trim($data['player_name']) : '';
        $errors = [];
        if (!is_int($playerId) || $playerId <= 0) {
            $errors['player_id'] = 'player_id must be a positive integer';
        }
        if ($name === '') {
            $errors['player_name'] = 'player_name is required';
        }
        $note = is_string($data['note'] ?? null) ? trim($data['note']) : null;
        if ($note !== null && mb_strlen($note) > 500) {
            $errors['note'] = 'note must be at most 500 characters';
        }
        if ($errors !== []) {
            throw new ValidationException('Invalid shortlist entry', $errors);
        }

        try {
            $this->pdo->prepare(
                'INSERT INTO shortlist (user_id, player_id, player_name, club, position, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)'
            )->execute([
                $userId,
                $playerId,
                mb_substr($name, 0, 120),
                is_string($data['club'] ?? null) ? mb_substr($data['club'], 0, 120) : null,
                is_string($data['position'] ?? null) ? mb_substr($data['position'], 0, 60) : null,
                $note === '' ? null : $note,
                gmdate('c'),
            ]);
        } catch (PDOException $e) {
            if (str_contains($e->getMessage(), 'UNIQUE')) {
                throw new ValidationException('Player is already on your shortlist', ['player_id' => 'duplicate'], 409);
            }
            throw $e;
        }
        $item = $this->find($userId, (int) $this->pdo->lastInsertId());
        assert($item !== null);

        return $item;
    }

    /** @return list<array<string, mixed>> */
    public function listForUser(int $userId): array
    {
        $stmt = $this->pdo->prepare('SELECT * FROM shortlist WHERE user_id = ? ORDER BY id DESC');
        $stmt->execute([$userId]);

        return array_map(fn (array $row): array => $this->hydrate($row), $stmt->fetchAll());
    }

    public function remove(int $userId, int $id): bool
    {
        $stmt = $this->pdo->prepare('DELETE FROM shortlist WHERE id = ? AND user_id = ?');
        $stmt->execute([$id, $userId]);

        return $stmt->rowCount() > 0;
    }

    /** @return array<string, mixed>|null */
    private function find(int $userId, int $id): ?array
    {
        $stmt = $this->pdo->prepare('SELECT * FROM shortlist WHERE id = ? AND user_id = ?');
        $stmt->execute([$id, $userId]);
        $row = $stmt->fetch();

        return is_array($row) ? $this->hydrate($row) : null;
    }

    /**
     * @param array<string, mixed> $row
     * @return array<string, mixed>
     */
    private function hydrate(array $row): array
    {
        return [
            'id' => (int) $row['id'],
            'player_id' => (int) $row['player_id'],
            'player_name' => (string) $row['player_name'],
            'club' => $row['club'],
            'position' => $row['position'],
            'note' => $row['note'],
            'created_at' => (string) $row['created_at'],
        ];
    }
}
