/**
 * Core UI Components
 * 
 * These components follow the Bold Typography Design System principles:
 * - Sharp corners (0px radius)
 * - Accent color (#FF3D00) for interactive states
 * - 150ms transitions with cubic-bezier(0.25, 0, 0, 1) easing
 * - WCAG AA contrast requirements (18.1:1 foreground/background)
 * - Proper ARIA labels and keyboard navigation support
 * - Minimum 44x44px touch targets
 */

export { Button } from './Button';
export type { ButtonProps, ButtonVariant, ButtonSize } from './Button';

export { Input } from './Input';
export type { InputProps } from './Input';

export { Container } from './Container';
export type { ContainerProps, ContainerVariant } from './Container';
