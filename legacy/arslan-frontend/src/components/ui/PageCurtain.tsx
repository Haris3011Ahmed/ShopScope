/** Mount once per page component. Covers its position:relative parent
 *  only (not the sidebar), sweeps away left-to-right, revealing content
 *  that's staggering in underneath. Each page uses its own instance, so
 *  navigating between pages re-triggers it fresh every time. */
export function PageCurtain() {
  return <div className="page-curtain" aria-hidden />;
}
