<?php

declare(strict_types=1);

namespace App\Service;

use App\Http\Request;
use PDO;

/**
 * User registration/login with bcrypt password hashes and opaque bearer tokens.
 * Only a SHA-256 hash of each token is stored, so a leaked database does not leak sessions.
 *
 * @phpstan-type User array{id: int, name: string, email: string, created_at: string}
 */
final class AuthService
{
    public function __construct(private readonly PDO $pdo, private readonly int $ttlHours = 168)
    {
    }

    /**
     * @return array{user: User, token: string}
     * @throws ValidationException
     */
    public function register(string $name, string $email, string $password): array
    {
        $name = trim($name);
        $email = strtolower(trim($email));
        $errors = [];
        if ($name === '' || mb_strlen($name) > 80) {
            $errors['name'] = 'Name is required (max 80 characters)';
        }
        if (filter_var($email, FILTER_VALIDATE_EMAIL) === false) {
            $errors['email'] = 'A valid email address is required';
        }
        if (strlen($password) < 8) {
            $errors['password'] = 'Password must be at least 8 characters';
        }
        if ($errors !== []) {
            throw new ValidationException('Invalid registration data', $errors);
        }
        if ($this->findByEmail($email) !== null) {
            throw new ValidationException('Email is already registered', ['email' => 'Email is already registered'], 409);
        }

        $stmt = $this->pdo->prepare('INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)');
        $stmt->execute([$name, $email, password_hash($password, PASSWORD_DEFAULT), gmdate('c')]);
        $user = $this->findById((int) $this->pdo->lastInsertId());
        assert($user !== null);

        return ['user' => $user, 'token' => $this->issueToken($user['id'])];
    }

    /** @return array{user: User, token: string}|null null when the credentials are wrong */
    public function login(string $email, string $password): ?array
    {
        $stmt = $this->pdo->prepare('SELECT id, password_hash FROM users WHERE email = ?');
        $stmt->execute([strtolower(trim($email))]);
        /** @var array{id: int|string, password_hash: string}|false $row */
        $row = $stmt->fetch();
        if ($row === false || !password_verify($password, $row['password_hash'])) {
            return null;
        }
        $user = $this->findById((int) $row['id']);
        assert($user !== null);

        return ['user' => $user, 'token' => $this->issueToken($user['id'])];
    }

    /** @return User|null */
    public function userFromRequest(Request $request): ?array
    {
        $token = $request->bearerToken();
        if ($token === null) {
            return null;
        }
        $stmt = $this->pdo->prepare('SELECT user_id FROM sessions WHERE token_hash = ? AND expires_at > ?');
        $stmt->execute([hash('sha256', $token), gmdate('c')]);
        $userId = $stmt->fetchColumn();

        return $userId === false ? null : $this->findById((int) $userId);
    }

    public function logout(Request $request): void
    {
        $token = $request->bearerToken();
        if ($token !== null) {
            $this->pdo->prepare('DELETE FROM sessions WHERE token_hash = ?')->execute([hash('sha256', $token)]);
        }
    }

    private function issueToken(int $userId): string
    {
        $token = bin2hex(random_bytes(32));
        $this->pdo->prepare('DELETE FROM sessions WHERE expires_at <= ?')->execute([gmdate('c')]);
        $this->pdo->prepare('INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)')
            ->execute([hash('sha256', $token), $userId, gmdate('c', time() + $this->ttlHours * 3600)]);

        return $token;
    }

    /** @return User|null */
    private function findById(int $id): ?array
    {
        $stmt = $this->pdo->prepare('SELECT id, name, email, created_at FROM users WHERE id = ?');
        $stmt->execute([$id]);

        return $this->hydrate($stmt->fetch());
    }

    /** @return User|null */
    private function findByEmail(string $email): ?array
    {
        $stmt = $this->pdo->prepare('SELECT id, name, email, created_at FROM users WHERE email = ?');
        $stmt->execute([$email]);

        return $this->hydrate($stmt->fetch());
    }

    /** @return User|null */
    private function hydrate(mixed $row): ?array
    {
        if (!is_array($row)) {
            return null;
        }

        return [
            'id' => (int) $row['id'],
            'name' => (string) $row['name'],
            'email' => (string) $row['email'],
            'created_at' => (string) $row['created_at'],
        ];
    }
}
