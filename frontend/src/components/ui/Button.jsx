// One button style for the whole app.
// variant: primary | secondary | ghost | danger; size: sm | md.
// Pass an icon component (from lucide-react) as `icon`.
function Button({
  variant = "secondary",
  size = "md",
  icon: Icon,
  iconOnly = false,
  className = "",
  type = "button",
  children,
  ...props
}) {
  const classes = [
    "btn",
    `btn-${variant}`,
    `btn-${size}`,
    iconOnly ? "btn-icon-only" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <button type={type} className={classes} {...props}>
      {Icon && <Icon className="btn-icon" size={size === "sm" ? 16 : 18} aria-hidden="true" />}
      {iconOnly ? <span className="sr-only">{children}</span> : children}
    </button>
  );
}

export default Button;
