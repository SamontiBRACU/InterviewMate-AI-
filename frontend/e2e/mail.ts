import { expect, type APIRequestContext } from "@playwright/test";

const MAIL = process.env.MAIL_URL ?? "http://localhost:8025";

export async function emailedLink(request: APIRequestContext, to: string, path: string): Promise<string> {
  let link = "";
  await expect
    .poll(async () => {
      const found = await (await request.get(`${MAIL}/api/v1/search?query=${encodeURIComponent(`to:${to}`)}`)).json();
      for (const item of found.messages ?? []) {
        const message = await (await request.get(`${MAIL}/api/v1/message/${item.ID}`)).json();
        link = message.Text.match(new RegExp(`http\\S+/${path}#token=[\\w-]+`))?.[0] ?? link;
      }
      return link;
    }, { timeout: 20_000 })
    .not.toBe("");
  return link;
}
