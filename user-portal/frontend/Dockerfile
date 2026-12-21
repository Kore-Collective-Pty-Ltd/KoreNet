FROM node:20-alpine AS build

WORKDIR /app

COPY package*.json ./
RUN npm install --no-audit --no-fund

ARG REACT_APP_API_URL
ARG REACT_APP_M365_CLIENT_ID
ARG REACT_APP_M365_TENANT_ID
ARG REACT_APP_M365_REDIRECT_URI

ENV REACT_APP_API_URL=${REACT_APP_API_URL}
ENV REACT_APP_M365_CLIENT_ID=${REACT_APP_M365_CLIENT_ID}
ENV REACT_APP_M365_TENANT_ID=${REACT_APP_M365_TENANT_ID}
ENV REACT_APP_M365_REDIRECT_URI=${REACT_APP_M365_REDIRECT_URI}

COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/build /usr/share/nginx/html
EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
