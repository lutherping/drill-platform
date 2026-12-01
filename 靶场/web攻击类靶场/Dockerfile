FROM php:8.2-apache

# 容器内部监听 80 端口
ENV TZ=Asia/Shanghai

# mysqli 为 PHP 官方镜像自带源码，可离线编译安装
RUN docker-php-ext-install mysqli \
    && a2enmod rewrite

COPY src/ /var/www/html/

RUN chown -R www-data:www-data /var/www/html

EXPOSE 80

CMD ["apache2-foreground"]
