<?php

declare(strict_types=1);

use App\App;
use App\Config;
use App\Database;
use App\Http\Request;

require __DIR__ . '/../vendor/autoload.php';

$config = Config::fromEnv();
$app = new App($config, Database::connect($config->dbPath));
$app->handle(Request::fromGlobals())->send();
