import { Auth0Client } from "@auth0/nextjs-auth0/server";

type AuthenticationMode = "disabled" | "auth0";

let client: Auth0Client | undefined;

export function getAuthenticationMode(): AuthenticationMode {
  const mode = process.env.BI_AUTH_MODE ?? "disabled";

  if (mode !== "disabled" && mode !== "auth0") {
    throw new Error("Invalid frontend authentication mode.");
  }

  return mode;
}

function requireEnvironmentVariable(name: string): string {
  const value = process.env[name];

  if (!value?.trim()) {
    throw new Error(
      `Missing authentication configuration: ${name}`
    );
  }

  return value;
}

export function getAuth0(): Auth0Client {
  if (getAuthenticationMode() !== "auth0") {
    throw new Error("Auth0 authentication is disabled.");
  }

  if (!client) {
    client = new Auth0Client({
      domain: requireEnvironmentVariable("AUTH0_DOMAIN"),

      clientId: requireEnvironmentVariable(
        "AUTH0_CLIENT_ID"
      ),

      clientSecret: requireEnvironmentVariable(
        "AUTH0_CLIENT_SECRET"
      ),

      secret: requireEnvironmentVariable("AUTH0_SECRET"),

      appBaseUrl: requireEnvironmentVariable("APP_BASE_URL"),

      authorizationParameters: {
        audience: requireEnvironmentVariable(
          "AUTH0_AUDIENCE"
        ),
        scope: "openid profile email bi:access",
      },

      // Allow up to 30 seconds for Auth0 HTTP requests.
      httpTimeout: 30000,

      // Keep access tokens on the server.
      enableAccessTokenEndpoint: false,
    });
  }

  return client;
}
