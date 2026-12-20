<?php

declare(strict_types=1);

namespace App\Tests\Unit;

use App\Database;
use App\Http\Request;
use App\Service\AuthService;
use App\Service\ValidationException;
use PDO;
use PHPUnit\Framework\TestCase;

final class AuthServiceTest extends TestCase
{
    private PDO $pdo;
    private AuthService $auth;

    protected function setUp(): void
    {
        $this->pdo = Database::connect(':memory:');
        $this->auth = new AuthService($this->pdo, 1);
    }

    public function testRegisterHashesPasswordAndIssuesToken(): void
    {
        $result = $this->auth->register('Coach', 'Coach@Example.com', 'secret123');

        self::assertSame('coach@example.com', $result['user']['email']);
        self::assertMatchesRegularExpression('/^[a-f0-9]{64}$/', $result['token']);
        $hash = $this->pdo->query('SELECT password_hash FROM users')->fetchColumn();
        self::assertIsString($hash);
        self::assertNotSame('secret123', $hash);
        self::assertTrue(password_verify('secret123', $hash));
        // Only the token's hash is stored.
        $stored = $this->pdo->query('SELECT token_hash FROM sessions')->fetchColumn();
        self::assertSame(hash('sha256', $result['token']), $stored);
    }

    public function testRejectsInvalidInput(): void
    {
        try {
            $this->auth->register('', 'not-an-email', 'short');
            self::fail('Expected ValidationException');
        } catch (ValidationException $e) {
            self::assertSame(422, $e->status);
            self::assertArrayHasKey('name', $e->fields);
            self::assertArrayHasKey('email', $e->fields);
            self::assertArrayHasKey('password', $e->fields);
        }
    }

    public function testDuplicateEmailIsConflict(): void
    {
        $this->auth->register('A', 'a@example.com', 'secret123');
        $this->expectException(ValidationException::class);
        $this->expectExceptionMessage('already registered');
        $this->auth->register('B', 'A@example.com', 'secret456');
    }

    public function testLoginAndTokenLookup(): void
    {
        $this->auth->register('Coach', 'coach@example.com', 'secret123');

        self::assertNull($this->auth->login('coach@example.com', 'wrong-password'));
        $login = $this->auth->login('coach@example.com', 'secret123');
        self::assertNotNull($login);

        $request = new Request('GET', '/', [], '', ['authorization' => 'Bearer ' . $login['token']]);
        self::assertSame('Coach', $this->auth->userFromRequest($request)['name'] ?? null);

        $this->auth->logout($request);
        self::assertNull($this->auth->userFromRequest($request));
    }

    public function testExpiredTokenIsRejected(): void
    {
        $token = $this->auth->register('Coach', 'coach@example.com', 'secret123')['token'];
        $this->pdo->exec("UPDATE sessions SET expires_at = '2000-01-01T00:00:00+00:00'");

        self::assertNull($this->auth->userFromRequest(new Request('GET', '/', [], '', ['authorization' => "Bearer $token"])));
    }
}
