"use client";

interface GlobalErrorProps {
  error: Error & {
    digest?: string;
  };
  reset: () => void;
}

export default function GlobalError({
  error,
  reset,
}: GlobalErrorProps) {
  return (
    <html lang="en">
      <body
        style={{
          margin: 0,
          fontFamily: "Arial, Helvetica, sans-serif",
          backgroundColor: "#f8fafc",
          color: "#0f172a",
        }}
      >
        <main
          role="alert"
          style={{
            minHeight: "100vh",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "24px",
            boxSizing: "border-box",
          }}
        >
          <section
            style={{
              maxWidth: "520px",
              width: "100%",
              backgroundColor: "#ffffff",
              border: "1px solid #e2e8f0",
              borderRadius: "16px",
              padding: "32px",
              textAlign: "center",
              boxSizing: "border-box",
            }}
          >
            <p
              style={{
                color: "#2563eb",
                fontWeight: 600,
              }}
            >
              Agentic BI
            </p>

            <h1>Application unavailable</h1>

            <p
              style={{
                color: "#64748b",
                lineHeight: 1.6,
              }}
            >
              The application encountered an unexpected
              error. Please try again.
            </p>

            {error.digest && (
              <p
                style={{
                  fontSize: "12px",
                  color: "#64748b",
                }}
              >
                Error reference: {error.digest}
              </p>
            )}

            <button
              type="button"
              onClick={reset}
              style={{
                marginTop: "16px",
                padding: "12px 24px",
                backgroundColor: "#2563eb",
                color: "#ffffff",
                border: 0,
                borderRadius: "8px",
                cursor: "pointer",
                fontWeight: 600,
              }}
            >
              Restart application
            </button>
          </section>
        </main>
      </body>
    </html>
  );
}
