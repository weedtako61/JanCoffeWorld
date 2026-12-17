import { createServer } from "node:http";

const companyName = process.env.COMPANY_NAME ?? "JanCoffeWorld";
const port = Number.parseInt(process.env.PORT ?? "3000", 10);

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
  "  <title>" + company + " — всё для кофеен</title>",
  "  <style>",
  "    body{margin:0;min-height:100vh;display:grid;place-items:center;padding:24px;box-sizing:border-box;background:#f7f3ee;color:#2f211b;font-family:Arial,sans-serif}",
  "    main{max-width:760px;padding:48px;background:#fff;border-radius:24px;box-shadow:0 18px 60px #3a241514}",
  "    h1{font-size:clamp(32px,6vw,58px);line-height:1.05}",
  "    p{color:#68564d;line-height:1.65}",
  "    a{display:inline-block;margin-top:16px;padding:14px 22px;border-radius:999px;background:#4a2d20;color:#fff;text-decoration:none}",
  "  </style>",
  "</head>",
  "<body>",
  "  <main>",
  "    <p>JanCoffeWorld · Этап 0</p>",
  "    <h1>Всё для вашей кофейни</h1>",
  "    <p>Каркас витрины запущен. Каталог, комплекты под ключ, калькулятор себестоимости и оформление заказа будут добавлены на следующих этапах.</p>",
  '    <a href="http://localhost:8000/docs">Проверить API</a>',
  "    <p>" + company + "</p>",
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
  process.stdout.write("JanCoffeWorld storefront bootstrap listening on " + port + "\n");
});
