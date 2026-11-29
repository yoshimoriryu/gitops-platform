export default function Footer() {
  return (
    <footer className="border-t border-sqe-border px-6 py-10 sm:px-10 lg:px-16">
      <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-4 text-xs text-white/30 sm:flex-row sm:items-center">
        <div className="flex items-center gap-2">
          <span className="font-extrabold lowercase gradient-text">procal</span>
          <span>· Project Cost Calculator</span>
        </div>
        <span>© {new Date().getFullYear()} procal</span>
      </div>
    </footer>
  );
}
