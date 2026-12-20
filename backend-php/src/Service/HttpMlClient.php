<?php

declare(strict_types=1);

namespace App\Service;

/** cURL implementation of MlClient (base URL from ML_SERVICE_URL, e.g. http://ml-service:5000). */
final class HttpMlClient implements MlClient
{
    public function __construct(private readonly string $baseUrl, private readonly int $timeoutSeconds = 30)
    {
    }

    public function request(string $method, string $path, array $query = [], ?array $body = null): MlResponse
    {
        $url = $this->baseUrl . $path . ($query === [] ? '' : '?' . http_build_query($query));
        $ch = curl_init($url);
        $headers = ['Accept: application/json'];
        $options = [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_CUSTOMREQUEST => $method,
            CURLOPT_CONNECTTIMEOUT => 5,
            CURLOPT_TIMEOUT => $this->timeoutSeconds,
        ];
        if ($body !== null) {
            $options[CURLOPT_POSTFIELDS] = json_encode($body, JSON_PRESERVE_ZERO_FRACTION);
            $headers[] = 'Content-Type: application/json';
        }
        $options[CURLOPT_HTTPHEADER] = $headers;
        curl_setopt_array($ch, $options);

        $raw = curl_exec($ch);
        $status = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
        $error = curl_error($ch);
        curl_close($ch);

        if (!is_string($raw) || $status === 0) {
            throw new MlUnavailableException('ML service unreachable: ' . $error);
        }
        $data = json_decode($raw, true);

        return new MlResponse($status, is_array($data) ? $data : ['error' => 'Invalid JSON from ML service']);
    }
}
