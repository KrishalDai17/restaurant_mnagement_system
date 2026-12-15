# Flutter Web Build & Serve (Nginx)
# For Android/iOS, build locally with `flutter build apk` / `flutter build ios`
# and distribute via Play Store / TestFlight / Firebase App Distribution.
# This Dockerfile targets the web build, useful for tablets/kiosks via browser.

# Stage 1: Build
FROM ghcr.io/cirruslabs/flutter:3.16.5 AS build

WORKDIR /app
COPY pubspec.* ./
RUN flutter pub get

COPY . .
RUN flutter build web --release \
    --dart-define=API_BASE_URL=https://api.yourrestaurant.com/api/v1 \
    --dart-define=WS_URL=wss://api.yourrestaurant.com/ws/connect

# Stage 2: Serve with Nginx
FROM nginx:alpine

COPY --from=build /app/build/web /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD wget --quiet --tries=1 --spider http://localhost/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
