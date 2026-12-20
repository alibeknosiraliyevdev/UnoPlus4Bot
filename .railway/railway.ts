// The project on Railway. See "Deployment" in README.md.
import { defineRailway, github, postgres, preserve, project, service } from "railway/iac";

export default defineRailway(() => {
  const db = postgres("postgres");

  // The API, the Mini App and the bot in one process. How it is built and started is in railpack.json.
  const app = service("app", {
    source: github("alibeknosiraliyevdev/UnoPlus4Bot", { branch: "main" }),
    preDeploy: "alembic -c backend/alembic.ini upgrade head",
    healthcheck: "/health",
    // Telegram lets only one process receive the bot's messages.
    replicas: 1,
    env: {
      DATABASE_URL: db.env.DATABASE_URL,
      RUN_BOT: "true",
      JWT_SECRET: { generator: "${{secret(64)}}", isSealed: true },
      // Entered on Railway, never in this file.
      BOT_TOKEN: preserve(),
      ADMIN_ID: preserve(),
    },
  });

  return project("uno", { resources: [db, app] });
});
