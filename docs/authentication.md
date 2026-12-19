# Auth0 authentication — local deployment guide

This guide reproduces the authenticated local demonstration. It is intentionally separate from a public production deployment. Do not use real customer data or publish credentials.

## Architecture

The browser signs in through the Next.js Auth0 integration. Server-side routes obtain the user's API access token and forward it to FastAPI. FastAPI independently verifies the token and enforces ownership of the requested dataset. The frontend never needs the raw bearer token in browser storage.

The local Docker stack uses a dedicated project name and volumes. Its frontend is exposed at `http://localhost:3002`; the backend is reachable on the internal Compose network.

## 1. Configure an Auth0 tenant, API and application

In the Auth0 dashboard, create a Custom API called **Agentic BI API** with identifier `https://agentic-bi.example/api`. This value is an audience identifier; it does not need to be a hosted website.

Configure the API to match the verified demonstration:

| Setting | Value |
|---|---|
| Signing algorithm | RS256 |
| Maximum access token lifetime | 900 seconds |
| Implicit/hybrid token lifetime | 900 seconds |
| Role-based access control | Enabled |
| Add permissions in access token | Enabled |
| API permission | `bi:access` |
| User-delegated application access | Per-app authorization |
| Client (machine-to-machine) access | No apps allowed |
| Anonymous access | No anonymous application grants |

The maximum access token lifetime and the implicit/hybrid lifetime must satisfy Auth0's validation constraint.

Create a **Regular Web Application** named Agentic BI Web. Configure these URLs, using the exact localhost origin:

| Setting | Values |
|---|---|
| Allowed callback URLs | `http://localhost:3001/auth/callback`, `http://localhost:3002/auth/callback` |
| Allowed logout URLs | `http://localhost:3001`, `http://localhost:3002` |
| Allowed web origins | `http://localhost:3001`, `http://localhost:3002` |

Enable the desired database connection for this application and create two test users in that connection. Create a BI Analyst role, assign the API permission to the role, and assign the role to both users. In the Custom API's **Application Access** tab, edit Agentic BI Web's user-delegated access and grant only `bi:access`. The role assignment and application grant are separate controls; both are needed in this configuration.

If authorization fails because the application is not authorized for the audience, verify the application access grant and the exact API identifier. See [Auth0's API access policy guide](https://auth0.com/blog/developers-guide-api-access-policies-auth0/) for the relevant dashboard workflow.

## 2. Configure the backend public signing key

Run from the repository root. The script downloads the public certificate and extracts its RSA public key, rather than requiring a private signing key. The local implementation uses a pinned PEM file; automatic key rotation is not part of this release.

```bash
(
    set -euo pipefail
    umask 077

    read -r -p "Auth0 domain (without https://): " AUTH0_DOMAIN

    [[ "$AUTH0_DOMAIN" =~ ^[a-zA-Z0-9.-]+\.auth0\.com$ ]] || {
        echo "Enter a valid Auth0 tenant domain."
        exit 1
    }

    KEY_DIRECTORY="$(pwd)/data/processed/auth0"

    git check-ignore -q .env.auth.local
    git check-ignore -q data/processed/auth0/auth0-public-key.pem
    git check-ignore -q data/processed/auth0/auth0-docker-public-key.pem

    mkdir -p "$KEY_DIRECTORY"

    curl -fsS --proto '=https' --tlsv1.2 --max-time 30 \
        "https://$AUTH0_DOMAIN/pem" \
        -o "$KEY_DIRECTORY/auth0-certificate.pem"

    openssl x509 \
        -in "$KEY_DIRECTORY/auth0-certificate.pem" \
        -pubkey -noout > "$KEY_DIRECTORY/auth0-public-key.pem"

    openssl pkey -pubin \
        -in "$KEY_DIRECTORY/auth0-public-key.pem" -noout

    {
        printf 'AUTH0_DOMAIN=%q\n' "$AUTH0_DOMAIN"
        printf 'APP_ENVIRONMENT=development\n'
        printf 'AUTH_MODE=local_jwt\n'
        printf 'AUTH_ISSUER=%q\n' "https://$AUTH0_DOMAIN/"
        printf 'AUTH_AUDIENCE=https://agentic-bi.example/api\n'
        printf 'AUTH_PUBLIC_KEY_FILE=%q\n' "$KEY_DIRECTORY/auth0-public-key.pem"
        printf 'AUTH_MAX_TOKEN_LIFETIME_SECONDS=900\n'
    } > .env.auth.local

    install -m 0644 "$KEY_DIRECTORY/auth0-public-key.pem" \
        "$KEY_DIRECTORY/auth0-docker-public-key.pem"

    chmod 600 .env.auth.local
    echo "Backend authentication configuration created."
)
```

The public key is not a credential, but these local tenant-specific files are excluded from Git. Never download or commit a private signing key.

## 3. Configure the frontend

Retrieve the Client ID and Client Secret from **Applications → Agentic BI Web → Settings**. The Client Secret is not the Gemini API key or a LangSmith PAT.

```bash
(
    set -euo pipefail
    umask 077

    source .env.auth.local
    git check-ignore -q frontend/.env.auth.local
    git check-ignore -q .env.auth.docker.local

    read -r -p "Auth0 Client ID: " CLIENT_ID
    read -rs -p "Auth0 Client Secret: " CLIENT_SECRET
    echo
    test -n "$CLIENT_ID"
    test -n "$CLIENT_SECRET"

    SESSION_SECRET="$(openssl rand -hex 32)"

    {
        printf 'BI_AUTH_MODE=auth0\n'
        printf 'AUTH0_DOMAIN=%q\n' "$AUTH0_DOMAIN"
        printf 'AUTH0_CLIENT_ID=%q\n' "$CLIENT_ID"
        printf 'AUTH0_CLIENT_SECRET=%q\n' "$CLIENT_SECRET"
        printf 'AUTH0_SECRET=%q\n' "$SESSION_SECRET"
        printf 'AUTH0_AUDIENCE=%q\n' "$AUTH_AUDIENCE"
        printf 'APP_BASE_URL=http://localhost:3001\n'
        printf 'BACKEND_URL=http://127.0.0.1:8001\n'
    } > frontend/.env.auth.local

    if [ ! -f .env.auth.docker.local ]; then
        printf 'AUTH0_DOCKER_SECRET=%s\n' "$(openssl rand -hex 32)" \
            > .env.auth.docker.local
    fi

    chmod 600 frontend/.env.auth.local .env.auth.docker.local
    echo "Frontend and Docker authentication configuration created."
)
```

These are shell-sourceable ignored files. Do not print their contents, publish them, or add them to Git. The Docker session secret is separate from the native development session secret.

## 4. Build and run authenticated Docker

Ensure the base demonstration stack is stopped. Do not run two stacks on the same host port, and do not index concurrently with a running local Qdrant backend.

```bash
docker compose stop

./scripts/auth-compose.sh config --quiet
./scripts/auth-compose.sh build

./scripts/auth-compose.sh run --rm --no-deps \
    -e HF_HUB_OFFLINE=0 \
    -e TRANSFORMERS_OFFLINE=0 \
    -e EMBEDDING_LOCAL_FILES_ONLY=false \
    backend python -m backend.scripts.index_knowledge

./scripts/auth-compose.sh up -d --wait --wait-timeout 180
./scripts/auth-compose.sh ps
```

The first indexing run downloads the model. The demonstration should create three documents' worth of knowledge and seven stored vectors; repeat on changed knowledge with the stack stopped.

Do not run plain `docker compose config` with real secrets in the terminal if its output will be shared. Use `config --quiet` for syntax validation.

Visit [http://localhost:3002](http://localhost:3002) and sign in as the first test user. If switching between native and Docker sessions, use separate browser profiles or clear the previous localhost session through logout.

## 5. Opt in to live Gemini processing

The default authenticated Docker configuration keeps the provider key empty. To test live AI using only synthetic data, enter your Gemini key without printing it:

```bash
(
    set -euo pipefail
    read -rsp "Gemini API key: " BI_GEMINI_API_KEY
    echo
    test -n "$BI_GEMINI_API_KEY"
    export BI_GEMINI_API_KEY
    export BI_GEMINI_MODEL=gemini-3.5-flash-lite

    ./scripts/auth-compose.sh config --quiet
    ./scripts/auth-compose.sh up -d --no-deps \
        --force-recreate --wait --wait-timeout 180 backend
)
```

This is runtime environment configuration, not a secret-management service. Privileged local Docker administrators can access container environment variables. Live AI requests can incur provider charges; use the app's external AI consent control and synthetic examples only.

After testing, remove the key from the recreated backend:

```bash
unset BI_GEMINI_API_KEY
./scripts/auth-compose.sh up -d --no-deps \
    --force-recreate --wait --wait-timeout 180 backend

./scripts/auth-compose.sh exec -T backend \
    python -c 'import os; assert not os.getenv("GEMINI_API_KEY"); print("Gemini API key disabled")'
```

## 6. Verify access controls and session behavior

From an anonymous terminal:

```bash
curl -fsS http://localhost:3002/api/backend/health

for route in / /datasets /analyst /agent /results; do
    printf '%-15s ' "$route"
    curl -s -o /dev/null -w 'HTTP %{http_code}\n' "http://localhost:3002$route"
done

curl -s -o /dev/null -w 'HTTP %{http_code}\n' \
    http://localhost:3002/api/session

curl -s -o /dev/null -w 'HTTP %{http_code}\n' \
    http://localhost:3002/api/backend/api/v1/datasets/00000000-0000-4000-8000-000000000001/metrics
```

Expected: healthy public health endpoint, 307 redirections for protected pages, 401 for anonymous session and dataset API calls.

After sign-in, open [the authentication bridge](http://localhost:3002/api/backend/api/v1/auth/me) in the same authenticated browser. A successful response confirms that the backend verified the identity. Do not share the returned subject or browser cookies.

Upload the synthetic sales CSV using User A, and record the dataset identifier privately. Sign out, sign in as User B, upload the same file, and confirm that the IDs differ. Verify own dataset access and test cross-account access in both directions:

| Request | Expected result |
|---|---|
| User A accesses A's dataset metrics | 200 |
| User B accesses B's dataset metrics | 200 |
| User B accesses A's dataset metrics | 404 |
| User A accesses B's dataset metrics | 404 |
| Anonymous accesses dataset metrics | 401 |

The workspace should clear or isolate the previous user's selected data and analysis history. If the 900-second access token expires, sign in again. Refresh-token lifecycle and enterprise identity management are outside the demonstrated scope.

## 7. Native authenticated development (optional)

With the virtual environment activated, start the backend from the project root:

```bash
(
    set -a
    source .env.auth.local
    set +a

    export GEMINI_API_KEY=""
    export OPENAI_API_KEY=""
    export LANGSMITH_TRACING=false
    export LANGCHAIN_TRACING_V2=false

    python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001
)
```

In another terminal:

```bash
cd frontend
(
    set -a
    source .env.auth.local
    set +a

    npm run dev -- --hostname 127.0.0.1 --port 3001
)
```

Use `http://localhost:3001` in the browser because that is the configured callback origin. Docker and native development use different backend addresses.

## 8. Stop services and protect local data

```bash
./scripts/auth-compose.sh stop
```

This stops the authenticated stack without removing named volumes. Avoid destructive volume removal unless you explicitly intend to delete the datasets, knowledge index and cached embeddings.

The local release has not been hardened for public internet exposure. Public deployment needs TLS, robust issuer-key discovery and rotation, production-grade session and identity lifecycle, deployment secret management, distributed rate limits, persistent storage, monitoring and independent security review.
