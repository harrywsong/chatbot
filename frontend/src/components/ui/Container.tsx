import React from 'react';

export type ContainerVariant = 'default' | 'chat';

export interface ContainerProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: ContainerVariant;
  children: React.ReactNode;
}

/**
 * Container component following Bold Typography Design System
 * 
 * Features:
 * - Max-width: 1200px (max-w-5xl) for default, 768px (max-w-3xl) for chat
 * - Responsive padding: 24px mobile, 48px tablet, 64px desktop
 * - Centered with mx-auto
 * - Maintains proper spacing and alignment
 */
export const Container = React.forwardRef<HTMLDivElement, ContainerProps>(
  ({ variant = 'default', className = '', children, ...props }, ref) => {
    const variantClasses = {
      default: 'max-w-5xl',
      chat: 'max-w-3xl',
    };

    const classes = [
      variantClasses[variant],
      'mx-auto',
      'px-6',
      'md:px-12',
      'lg:px-16',
      className,
    ].filter(Boolean).join(' ');

    return (
      <div ref={ref} className={classes} {...props}>
        {children}
      </div>
    );
  }
);

Container.displayName = 'Container';
