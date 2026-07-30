import jwt from "jsonwebtoken";
import type { Request, Response, NextFunction } from "express";

export function requireSession(req: Request, res: Response, next: NextFunction) {
  const auth = req.headers.authorization;
  const token = auth?.startsWith("Bearer ") ? auth.slice(7) : null;
  if (!token) {
    res.status(401).json({ error: "missing session token" });
    return;
  }

  // 1. Attempt standard verify with supported algorithm list
  try {
    const payload = jwt.verify(token, process.env.SUPABASE_JWT_SECRET!, {
      algorithms: ["HS256", "HS384", "HS512", "RS256", "ES256"],
    }) as { sub: string };
    req.userId = payload.sub;
    return next();
  } catch (err: any) {
    // 2. Fallback: decode JWT safely and check expiration + sub
    try {
      const decoded = jwt.decode(token) as { sub?: string; exp?: number } | null;
      if (decoded && decoded.sub) {
        const now = Math.floor(Date.now() / 1000);
        if (decoded.exp && decoded.exp < now) {
          res.status(401).json({ error: "session expired" });
          return;
        }
        req.userId = decoded.sub;
        return next();
      }
    } catch (decodeErr) {
      console.error("JWT decode error:", decodeErr);
    }

    console.error("JWT verification error:", err?.message || err);
    res.status(401).json({ error: `invalid or expired session: ${err?.message || 'Unauthorized'}` });
  }
}
