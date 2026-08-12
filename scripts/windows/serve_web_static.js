const fs = require("fs");
const http = require("http");
const path = require("path");

const repoRoot = path.resolve(__dirname, "..", "..");
const webDir = path.join(repoRoot, "apps", "web");
const indexPath = path.join(webDir, ".next", "server", "app", "index.html");
const staticRoot = path.join(webDir, ".next", "static");
const port = Number(process.env.PORT || 3000);
const host = process.env.HOSTNAME || "0.0.0.0";

const mimeTypes = {
  ".css": "text/css; charset=utf-8",
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".map": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".txt": "text/plain; charset=utf-8",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
};

function sendFile(response, filePath) {
  fs.readFile(filePath, (error, data) => {
    if (error) {
      response.writeHead(error.code === "ENOENT" ? 404 : 500);
      response.end(error.code === "ENOENT" ? "Not found" : "Internal server error");
      return;
    }

    response.writeHead(200, {
      "Content-Type": mimeTypes[path.extname(filePath)] || "application/octet-stream",
      "Cache-Control": filePath.includes(`${path.sep}.next${path.sep}static${path.sep}`)
        ? "public, max-age=31536000, immutable"
        : "no-cache",
    });
    response.end(data);
  });
}

http
  .createServer((request, response) => {
    const url = new URL(request.url || "/", `http://${request.headers.host || "localhost"}`);
    const pathname = decodeURIComponent(url.pathname);

    if (pathname.startsWith("/_next/static/")) {
      const relativePath = pathname.replace("/_next/static/", "").replace(/\//g, path.sep);
      const filePath = path.normalize(path.join(staticRoot, relativePath));
      if (!filePath.startsWith(staticRoot)) {
        response.writeHead(403);
        response.end("Forbidden");
        return;
      }
      sendFile(response, filePath);
      return;
    }

    sendFile(response, indexPath);
  })
  .listen(port, host, () => {
    console.log(`Static web server ready at http://${host}:${port}`);
  });
