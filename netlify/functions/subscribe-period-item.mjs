import handle from "../../lib/paymanager.mjs";
export default request => {
  const path = new URL(request.url).pathname.replace(/\/$/, "");
  const prefixes = ["/subscribePeriod/", "/.netlify/functions/subscribe-period-item/"];
  const prefix = prefixes.find(p => path.startsWith(p));
  const id = prefix ? path.slice(prefix.length) : "";
  if (!id || id.includes("/")) return Response.json({detail:"잘못된 API 경로"},{status:404});
  return handle(request, "/subscribePeriod/" + id);
};
