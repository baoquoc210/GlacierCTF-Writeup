# Debian 12
# PHP 8.4.6
# Apache 2.4.62
FROM docker.io/library/php@sha256:abce8fe7e3390e96d3ac52dff8e6f5ff9507f4a7bee2b18f11404b74d7efec66

RUN apt update -y && apt install -y zlib1g-dev make git && apt clean -y
RUN cd /tmp && git clone https://github.com/NoiseByNorthwest/php-spx.git && cd /tmp/php-spx && phpize && ./configure && make && make install

# Copy challenge required files
COPY config/php.ini $PHP_INI_DIR/php.ini
COPY config/spx.ini $PHP_INI_DIR/conf.d/spx.ini
RUN sed -i -e "s/DOCKERFILE_OVERWRITES_THIS_KEY/`tr -dc A-Za-z0-9 </dev/urandom | head -c 16`/g" $PHP_INI_DIR/conf.d/spx.ini
COPY web /var/www/html
COPY flag.txt /flag.txt

RUN tr -dc A-Za-z0-9 </dev/urandom | head -c 32 > /rcon.pw
