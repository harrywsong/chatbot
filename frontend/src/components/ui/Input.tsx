import React from 'react';

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
}

/**
 * Input component following Bold Typography Design System
 * 
 * Features:
 * - Sharp corners (0px radius)
 * - Accent border (2px) on focus
 * - Background: input color (#1A1A1A)
 * - Height: responsive (h-12 mobile, h-14 desktop)
 * - Font-size: 16px (prevents iOS zoom)
 * - 150ms transitions with cubic-bezier(0.25, 0, 0, 1) easing
 * - Focus states: 2px accent outline with 2px offset
 * - WCAG AA contrast requirements met
 */
export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ label, error, className = '', id, ...props }, ref) => {
    const inputId = id || label?.toLowerCase().replace(/\s+/g, '-');

    const inputClasses = [
      'w-full',
      'h-12',
      'md:h-14',
      'px-4',
      'text-base',
      'bg-input',
      'text-foreground',
      'border',
      'border-border',
      'rounded-none',
      'transition-colors',
      'duration-150',
      'placeholder:text-muted-foreground',
      'focus:border-accent',
      'focus:outline-none',
      'focus-visible:ring-2',
      'focus-visible:ring-accent',
      'focus-visible:ring-offset-2',
      'focus-visible:ring-offset-background',
      'disabled:cursor-not-allowed',
      'disabled:opacity-50',
      error ? 'border-accent' : '',
      className,
    ].filter(Boolean).join(' ');

    return (
      <div className="w-full">
        {label && (
          <label
            htmlFor={inputId}
            className="block mb-2 text-sm font-medium text-foreground uppercase tracking-wider"
          >
            {label}
          </label>
        )}
        <input
          ref={ref}
          id={inputId}
          className={inputClasses}
          {...props}
        />
        {error && (
          <p className="mt-2 text-sm text-accent" role="alert">
            {error}
          </p>
        )}
      </div>
    );
  }
);

Input.displayName = 'Input';
