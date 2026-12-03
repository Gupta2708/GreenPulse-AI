export default function Badge({ children, tone = "neutral", icon: Icon, className = "" }) {
  return (
    <span className={`badge badge--${tone} ${className}`.trim()}>
      {Icon && <Icon size={13} aria-hidden="true" />}
      {children}
    </span>
  );
}
