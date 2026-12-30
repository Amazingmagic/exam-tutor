export function SiteFooter({ className = '' }: { className?: string }) {
  const icp = (import.meta.env.VITE_ICP_NUMBER ?? '').trim()
  if (!icp) return null
  return (
    <footer className={`pt-6 pb-2 text-center text-[11px] tracking-wide text-dim ${className}`}>
      <a href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer" className="hover:text-ink2 hover:underline">
        {icp}
      </a>
    </footer>
  )
}
