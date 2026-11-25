FROM node:22-slim

WORKDIR /app

COPY apps/web/package*.json ./
RUN npm install

COPY apps/web/ ./

EXPOSE 4200
CMD ["npx", "ng", "serve", "--host", "0.0.0.0", "--port", "4200"]
