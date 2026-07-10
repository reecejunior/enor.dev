import crypto from "crypto";

const PEPPER = process.env.API_KEY_PEPPER!;

export function generateApiKey() {
  const secret = crypto.randomBytes(24).toString("base64url");
  const rawKey = `enor_live_${secret}`;
  return {
    rawKey,
    prefix: rawKey.slice(0, 14),
    lastFour: rawKey.slice(-4),
    hashedKey: hashPresentedKey(rawKey),
  };
}

export function hashPresentedKey(rawKey: string) {
  return crypto.createHmac("sha256", PEPPER).update(rawKey).digest("hex");
}
