import { useEffect, useState } from "react";
import { getKey, setKey } from "./api";
import { DetailView } from "./components/DetailView";
import { RequestsView } from "./components/RequestsView";

function useHashRoute(): string {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const on = () => setHash(window.location.hash);
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash;
}

function KeyGate({ onSet }: { onSet: () => void }) {
  const [value, setValue] = useState("");
  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          setKey(value.trim());
          onSet();
        }}
        className="flex w-full max-w-sm flex-col gap-3 rounded-lg border border-hair bg-surface p-6"
      >
        <h1 className="text-lg font-semibold text-ink">EnorAI Review Console</h1>
        <p className="text-sm text-muted">
          Enter the internal access key to view the audit console. This is a read-only viewer;
          it shows no patient content.
        </p>
        <input
          type="password"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="Internal dashboard key"
          className="rounded border border-hair bg-ground px-3 py-2 text-sm text-ink"
          autoFocus
        />
        <button className="rounded bg-accent px-3 py-2 text-sm font-medium text-white hover:opacity-90">
          Open console
        </button>
      </form>
    </div>
  );
}

export function App() {
  const hash = useHashRoute();
  const [hasKey, setHasKey] = useState(Boolean(getKey()));

  if (!hasKey) return <KeyGate onSet={() => setHasKey(true)} />;

  const detailMatch = hash.match(/^#\/r\/(.+)$/);

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b border-hair bg-ground/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-3">
          <a href="#/" className="flex items-baseline gap-2">
            <span className="text-base font-semibold text-ink">EnorAI</span>
            <span className="text-sm text-muted">Review Console</span>
          </a>
          <span className="text-[11px] uppercase tracking-wider text-muted">read-only · audit view</span>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-6">
        {detailMatch ? (
          <DetailView id={decodeURIComponent(detailMatch[1])} onBack={() => (window.location.hash = "#/")} />
        ) : (
          <RequestsView onOpen={(id) => (window.location.hash = `#/r/${encodeURIComponent(id)}`)} />
        )}
      </main>
    </div>
  );
}
