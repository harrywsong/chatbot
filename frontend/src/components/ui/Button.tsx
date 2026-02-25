import React from 'react';

export type ButtonVariant = 'primary' | 'secondary' | 'ghost';
export type ButtonSize = 'sm' | 'default' | 'lg';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  children: React.ReactNode;
}

/**
 * Button component following Bold Typography Design System
 * 
 * Variants:
 * - primary: Text-only with animated underline (no background fill)
 * - secondary: Border with full inversion on hover
 * - ghost: No border, underline appears on hover
 * 
 * All buttons:
 * - Sharp corners (0px radius)
 * - 150ms transitions with cubic-bezier(0.25, 0, 0, 1) easing
 * - Focus states: 2px accent ring with 2px offset
 * - Touch targets: minimum 44x44px
 */
export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ variant = 'primary', size = 'default', className = '', children, disabled, ...props }, ref) => {
    // Base classes for all buttons
    const baseClasses = [
      'inline-flex',
      'items-center',
      'justify-center',
      'whitespace-nowrap',
      'font-semibold',
      'uppercase',
      'tracking-wider',
      'transition-all',
      'duration-150',
      'focus-visible:outline-none',
      'focus-visible:ring-2',
      'focus-visible:ring-accent',
      'focus-visible:ring-offset-2',
      'focus-visible:ring-offset-background',
      'disabled:pointer-events-none',
      'disabled:opacity-50',
      'active:translate-y-px',
    ].join(' ');

    // Size-specific classes
    const sizeClasses = {
      sm: 'py-2 text-sm gap-2 min-h-[44px]',
      default: 'py-3 text-base gap-2.5 min-h-[44px]',
      lg: 'py-4 text-lg gap-3 min-h-[44px]',
    };

    // Variant-specific classes
    const variantClasses = {
      primary: [
        'px-0',
        'text-accent',
        'relative',
        'group',
      ].join(' '),
      secondary: [
        'px-6',
        'border',
        'border-foreground',
        'text-foreground',
        'hover:bg-foreground',
        'hover:text-background',
      ].join(' '),
      ghost: [
        'px-4',
        'text-muted-foreground',
        'hover:text-foreground',
        'relative',
        'group',
      ].join(' '),
    };

    const classes = `${baseClasses} ${sizeClasses[size]} ${variantClasses[variant]} ${className}`;

    return (
      <button
        ref={ref}
        className={classes}
        disabled={disabled}
        {...props}
      >
        {children}
        {/* Animated underline for primary and ghost variants */}
        {variant === 'primary' && (
          <span
            className="absolute bottom-0 left-0 h-0.5 w-full bg-accent transition-transform duration-150 scale-x-100 group-hover:scale-x-110 origin-left"
            aria-hidden="true"
          />
        )}
        {variant === 'ghost' && (
          <span
            className="absolute bottom-0 left-0 h-px w-full bg-foreground transition-transform duration-150 scale-x-0 group-hover:scale-x-100 origin-left"
            aria-hidden="true"
          />
        )}
      </button>
    );
  }
);

Button.displayName = 'Button';
