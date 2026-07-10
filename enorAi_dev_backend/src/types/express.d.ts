import type { ApiKey } from "@prisma/client";

declare global {
  namespace Express {
    interface Request {
      userId?: string;
      apiKey?: ApiKey;
    }
  }
}
