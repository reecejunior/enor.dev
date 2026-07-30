import { Link, useLocation } from 'react-router-dom';
import { Search, Moon, Sun, Menu, X, ChevronDown } from 'lucide-react';
import { useTheme } from '../hooks/useTheme';
import { useState, useEffect } from 'react';
import SearchModal from './SearchModal';
import { useApiKey } from '../hooks/useApiKey';

interface NavbarProps {
  onToggleSidebar?: () => void;
  sidebarOpen?: boolean;
  showSidebarToggle?: boolean;
}

export default function Navbar({ onToggleSidebar, sidebarOpen, showSidebarToggle }: NavbarProps) {
  const { isDark, toggleTheme } = useTheme();
  const { apiKey, setApiKey } = useApiKey();
  const [searchOpen, setSearchOpen] = useState(false);
  const [apiDropdownOpen, setApiDropdownOpen] = useState(false);
  const location = useLocation();

  // ⌘K shortcut
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        setSearchOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, []);

  // Close dropdown when clicking outside
  useEffect(() => {
    if (!apiDropdownOpen) return;
    const handler = () => setApiDropdownOpen(false);
    window.addEventListener('click', handler);
    return () => window.removeEventListener('click', handler);
  }, [apiDropdownOpen]);

  const isDocsActive = location.pathname.startsWith('/docs');

  return (
    <>
      <header className="fixed top-0 left-0 right-0 z-50 h-14 bg-white/90 dark:bg-zinc-950/90 backdrop-blur-md border-b border-zinc-200 dark:border-zinc-800/80">
        <div className="h-full flex items-center justify-between px-4 lg:px-8 max-w-7xl mx-auto">
          {/* Left: Hamburger + Logo */}
          <div className="flex items-center gap-3">
            {showSidebarToggle && (
              <button
                onClick={onToggleSidebar}
                className="lg:hidden p-1.5 rounded-md hover:bg-zinc-100 dark:hover:bg-zinc-800 text-zinc-600 dark:text-zinc-400 transition-colors"
                aria-label="Toggle menu"
              >
                {sidebarOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
              </button>
            )}

            <Link to="/" className="flex items-center gap-2.5 group">
              <div className="w-6 h-6 rounded-md bg-zinc-900 dark:bg-zinc-100 flex items-center justify-center text-white dark:text-zinc-950 font-mono font-bold text-xs shadow-sm">
                E
              </div>
              <span className="text-sm font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
                EnorAI Developers
              </span>
            </Link>

            {/* Navigation links */}
            <nav className="hidden md:flex items-center gap-1 ml-6">
              <Link
                to="/"
                className={`px-3 py-1.5 rounded-md text-xs font-medium transition-all ${location.pathname === '/'
                    ? 'text-zinc-900 dark:text-zinc-100 bg-zinc-100 dark:bg-zinc-800/80'
                    : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-50 dark:hover:bg-zinc-900'
                  }`}
              >
                Home
              </Link>

              <div className="relative">
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    setApiDropdownOpen(!apiDropdownOpen);
                  }}
                  className={`flex items-center gap-1 px-3 py-1.5 rounded-md text-xs font-medium transition-all ${isDocsActive
                      ? 'text-zinc-900 dark:text-zinc-100 bg-zinc-100 dark:bg-zinc-800/80'
                      : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-50 dark:hover:bg-zinc-900'
                    }`}
                >
                  API
                  <ChevronDown className="w-3.5 h-3.5 opacity-60" />
                </button>

                {apiDropdownOpen && (
                  <div className="absolute top-full left-0 mt-1.5 w-60 bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg shadow-xl py-1 z-50">
                    <Link
                      to="/docs/overview"
                      className="block px-3.5 py-2 hover:bg-zinc-50 dark:hover:bg-zinc-800/60 transition-colors"
                    >
                      <span className="block text-xs font-medium text-zinc-900 dark:text-zinc-100">Docs</span>
                      <span className="block text-[11px] text-zinc-500 dark:text-zinc-400 mt-0.5">Guides and concepts</span>
                    </Link>
                    <Link
                      to="/docs/api-reference/authentication"
                      className="block px-3.5 py-2 hover:bg-zinc-50 dark:hover:bg-zinc-800/60 transition-colors border-t border-zinc-100 dark:border-zinc-800/40"
                    >
                      <span className="block text-xs font-medium text-zinc-900 dark:text-zinc-100">API Reference</span>
                      <span className="block text-[11px] text-zinc-500 dark:text-zinc-400 mt-0.5">Endpoints and parameters</span>
                    </Link>
                  </div>
                )}
              </div>
            </nav>
          </div>

          {/* Right: Search + Actions */}
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setSearchOpen(true)}
              className="hidden sm:flex items-center gap-3 w-48 lg:w-56 px-3 py-1.5 rounded-md bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 hover:border-zinc-300 dark:hover:border-zinc-700 transition-all text-zinc-400 dark:text-zinc-500 text-xs group"
            >
              <Search className="w-3.5 h-3.5 shrink-0 text-zinc-400" />
              <span className="flex-1 text-left">Start searching</span>
              <kbd className="hidden lg:inline-flex items-center px-1.5 py-0.5 rounded bg-white dark:bg-zinc-800 text-[10px] font-mono border border-zinc-200 dark:border-zinc-700 text-zinc-500 dark:text-zinc-400">
                ⌘K
              </kbd>
            </button>

            <button
              onClick={() => setSearchOpen(true)}
              className="sm:hidden p-1.5 rounded-md hover:bg-zinc-100 dark:hover:bg-zinc-800 text-zinc-600 dark:text-zinc-400 transition-colors"
              aria-label="Search"
            >
              <Search className="w-4 h-4" />
            </button>

            {/* API Key Input */}
            <div className="hidden lg:flex items-center">
              <input
                type="password"
                placeholder="Paste test API key..."
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                className="w-40 px-3 py-1 text-xs bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-md text-zinc-900 dark:text-zinc-100 placeholder:text-zinc-400 dark:placeholder:text-zinc-500 font-mono focus:outline-none focus:border-zinc-400 dark:focus:border-zinc-600 transition-colors"
              />
            </div>

            <Link
              to="/dashboard"
              className="hidden md:inline-flex items-center gap-1 px-3.5 py-1.5 bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-950 text-xs font-medium rounded-md hover:bg-zinc-800 dark:hover:bg-white active:scale-[0.98] transition-all shadow-sm shrink-0"
            >
              API Dashboard
              <span className="text-[11px] opacity-70">↗</span>
            </Link>

            <button
              onClick={toggleTheme}
              className="p-1.5 rounded-md hover:bg-zinc-100 dark:hover:bg-zinc-800 text-zinc-600 dark:text-zinc-400 transition-colors cursor-pointer"
              aria-label="Toggle theme"
            >
              {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </header>

      <SearchModal
        isOpen={searchOpen}
        onClose={() => setSearchOpen(false)}
      />
    </>
  );
}

