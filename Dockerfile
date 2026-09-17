FROM node:22-alpine

WORKDIR /app

COPY mern-book-crud/backend/package*.json ./
RUN npm ci --omit=dev

COPY mern-book-crud/backend/ ./

ENV NODE_ENV=production
EXPOSE 8000

CMD ["node", "server.js"]
