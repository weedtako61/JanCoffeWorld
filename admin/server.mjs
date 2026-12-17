import { createServer } from "node:http";

const companyName = process.env.COMPANY_NAME ?? "JanCoffeWorld";
const port = Number.parseInt(process.env.PORT ?? "4173", 10);

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => {
    const entities = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    };
    return entities[character];
  });
}

const company = escapeHtml(companyName);
const html = [
  "<!doctype html>",
  '<html lang="ru">',
  "<head>",
  '  <meta charset="utf-8">',
  '  <meta name="viewport" content="width=device-width, initial-scale=1">',
  "  <title>" + company + " — панель управления</title>",
  "  <style>",
  "    body{margin:0;min-height:100vh;display:grid;place-items:center;padding:24px;box-sizing:border-box;background:#f2f4f7;color:#202833;font-family:Arial,sans-serif}",
  "    main{max-width:680px;padding:48px;background:#fff;border:1px solid #e3e7ec;border-radius:18px}",
  "    h1{font-size:clamp(28px,5vw,42px)}",
  "    p{color:#596575;line-height:1.6}",
  "  </style>",
  "</head>",
  "<body>",
  "  <main>",
  "    <h1>Панель управления " + company + "</h1>",
  "    <p>Каркас админ-поддомена доступен. Управление товарами, складом, заказами, пользователями и аналитикой будет реализовано на этапе 2.</p>",
  "    <p>Состояние: bootstrap / stage 0</p>",
  "  </main>",
  "</body>",
  "</html>",
].join("\n");

const server = createServer((_request, response) => {
  response.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
  });
  response.end(html);
});

server.listen(port, "0.0.0.0", () => {
  process.stdout.write("JanCoffeWorld admin bootstrap listening on " + port + "\n");
});
