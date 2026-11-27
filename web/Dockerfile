FROM node:24-alpine
WORKDIR /app
COPY web/public ./public
COPY web/server.mjs ./
USER node
EXPOSE 8080
HEALTHCHECK --interval=5s --timeout=3s --start-period=8s --retries=3 CMD ["node","-e","fetch('http://127.0.0.1:8080/health',{signal:AbortSignal.timeout(2000)}).then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
CMD ["node","server.mjs"]
