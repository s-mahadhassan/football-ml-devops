# PHP backend image (multi-stage). Build context: ./backend-php
# Stage 1 installs production Composer dependencies; stage 2 is PHP 8.4 + Apache.

# ---- Stage 1: Composer dependencies (no dev packages) -----------------------
FROM composer:2 AS vendor
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-interaction --no-progress --prefer-dist --no-scripts --no-autoloader
COPY src/ src/
RUN composer dump-autoload --no-dev --optimize --classmap-authoritative

# ---- Stage 2: runtime -------------------------------------------------------
FROM php:8.4-apache
ARG APP_VERSION=1.0.0
ENV APP_VERSION=${APP_VERSION} \
    DB_PATH=/var/www/html/var/app.sqlite \
    ML_SERVICE_URL=http://ml-service:5000

LABEL org.opencontainers.image.title="football-backend-php" \
      org.opencontainers.image.version="${APP_VERSION}"

RUN a2enmod setenvif \
 && mv "$PHP_INI_DIR/php.ini-production" "$PHP_INI_DIR/php.ini" \
 && echo "expose_php = Off" > "$PHP_INI_DIR/conf.d/zz-app.ini" \
 && echo "ServerTokens Prod" >> /etc/apache2/conf-available/security.conf
COPY docker/apache.conf /etc/apache2/sites-available/000-default.conf

WORKDIR /var/www/html
COPY --from=vendor /app/vendor/ vendor/
COPY src/ src/
COPY public/ public/
RUN mkdir -p var && chown -R www-data:www-data var

EXPOSE 80
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=6 \
  CMD php -r '$c=@file_get_contents("http://127.0.0.1/api/health"); exit($c && json_decode($c,true)["status"]==="ok" ? 0 : 1);'
