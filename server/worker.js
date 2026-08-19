// Прокси к Game API GameJolt.
//
// Ключ игры живёт здесь, в секретах Cloudflare, и наружу не выходит. Игра
// ходит сюда без ключа — подписать запрос она больше не может, и это главное:
// ключ, уехавший в сборку, читает всякий, кто её скачал.
//
// Наружу открыто ровно три метода, которыми игра пользуется. Хранилище данных
// и таблицы рекордов не выставлены вовсе: их через этот адрес не позвать, и
// подменить сохранённое на стороне GameJolt нельзя. Ради этого всё и затеяно.
//
// Чего прокси не даёт: адрес виден в исходнике сборки, и человек может
// попросить выдать трофей себе. Так же было и с ключом в игре.

//: Куда ходим. Если запросы вдруг не проходят — прежняя игра работала с
//: http://gamejolt.com/api/game/v1, попробуйте его.
const API = "https://api.gamejolt.com/api/game/v1";

//: Что открыто наружу. Всё остальное — 404, включая /data-store/ и /scores/
const ALLOWED = new Set([
  "/users/auth/",
  "/trophies/",
  "/trophies/add-achieved/",
  "/sessions/open/",
  "/sessions/ping/",
  "/sessions/close/",
]);

//: Что берём из запроса игры. Остальные параметры отбрасываем, чтобы через
//: прокси нельзя было передать в API ничего своего
const PASS = ["username", "user_token", "trophy_id", "status"];

//: Только POST. Токен игрока идёт телом, а не в адресе: адреса запросов
//: попадают в журналы Cloudflare и в вывод `wrangler tail`, тела — нет.
//: Разреши мы заодно и GET — токен снова оказался бы в адресе при первой же
//: попытке что-нибудь проверить наспех.
const METHOD = "POST";

function reply(response, status = 200) {
  return new Response(JSON.stringify({ response }), {
    status,
    headers: { "content-type": "application/json; charset=utf-8" },
  });
}

async function sign(address, key) {
  // Подпись — хеш от всего адреса вместе с ключом. GameJolt принимает md5 или
  // sha1; берём sha1, он есть во встроенном WebCrypto и сторонних библиотек
  // не требует.
  const bytes = new TextEncoder().encode(address + key);
  const digest = await crypto.subtle.digest("SHA-1", bytes);

  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const method = url.pathname.endsWith("/") ? url.pathname : `${url.pathname}/`;

    if (request.method !== METHOD) {
      return reply({ success: "false", message: `только ${METHOD}` }, 405);
    }
    if (!ALLOWED.has(method)) {
      return reply({ success: "false", message: "метод не открыт" }, 404);
    }
    if (!env.GJ_KEY) {
      // Без ключа подписать нечем. Отвечаем честно: игра положит достижение в
      // очередь и попробует при следующем запуске
      return reply({ success: "false", message: "ключ не настроен" }, 500);
    }

    // Считаем по адресу игрока. Без этого любой, кто прочитал адрес воркера в
    // исходнике сборки, мог бы выбрать суточный лимит бесплатного тарифа, и
    // синхронизация легла бы у всех до следующих суток.
    //
    // Игра переживает отказ спокойно: недоставленное лежит с отметкой sync = 0
    // и уедет при следующем запуске.
    if (env.LIMITER) {
      const who = request.headers.get("CF-Connecting-IP") ?? "неизвестно";
      const { success } = await env.LIMITER.limit({ key: who });

      if (!success) {
        return reply({ success: "false", message: "слишком часто" }, 429);
      }
    }

    const values = new URLSearchParams({
      format: "json",
      game_id: env.GJ_GAME_ID ?? "790394",
    });

    // Ник и токен приходят телом. Разбираем сами, а не через formData: игра
    // шлёт их обычной строкой запроса, и лишний разбор многочастного тела
    // тут ни к чему
    const sent = new URLSearchParams(await request.text());

    for (const name of PASS) {
      const value = sent.get(name);
      if (value === null) continue;

      // Номер трофея — только цифры: через него в адрес не должно попасть
      // ничего постороннего
      if (name === "trophy_id" && !/^\d+$/.test(value)) {
        return reply({ success: "false", message: "номер трофея не число" }, 400);
      }

      values.set(name, value);
    }

    // Подписываем ровно ту строку, которую и отправим: подпись считается по
    // всему адресу целиком, и порядок параметров в ней важен
    const address = `${API}${method}?${values}`;
    const signed = `${address}&signature=${await sign(address, env.GJ_KEY)}`;

    let answer;
    try {
      answer = await fetch(signed, { headers: { accept: "application/json" } });
    } catch (error) {
      return reply({ success: "false", message: "GameJolt не ответил" }, 502);
    }

    // Ответ отдаём как есть: игра разбирает его тем же кодом, что и раньше
    return new Response(answer.body, {
      status: answer.status,
      headers: { "content-type": "application/json; charset=utf-8" },
    });
  },
};
