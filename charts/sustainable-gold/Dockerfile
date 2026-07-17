FROM node:18-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --production || npm install --production || true
COPY . .
RUN npm run build || true

FROM nginx:alpine
COPY --from=build /app/build /usr/share/nginx/html
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80 3000
CMD ["nginx", "-g", "daemon off;"]
