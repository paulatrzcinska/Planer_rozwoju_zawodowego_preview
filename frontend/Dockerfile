# Obraz frontendu: budowanie aplikacji React, a następnie serwowanie przez nginx.

# Etap 1: budowanie (kontrola typów + Vite) — Node tylko na czas budowania
FROM node:20-alpine AS budowanie
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Etap 2: lekki serwer z gotowymi plikami statycznymi
FROM nginx:stable-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=budowanie /app/dist /usr/share/nginx/html
EXPOSE 80
