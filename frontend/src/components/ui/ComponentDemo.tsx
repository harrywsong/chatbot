import React from 'react';
import { Button, Input, Container } from './index';

/**
 * Component Demo
 * 
 * This file demonstrates all the core UI components and their variants.
 * Used for visual testing and verification of the Bold Typography Design System.
 */
export const ComponentDemo: React.FC = () => {
  const [inputValue, setInputValue] = React.useState('');

  return (
    <div className="min-h-screen bg-background text-foreground py-20">
      <Container>
        <div className="space-y-16">
          {/* Header */}
          <div>
            <h1 className="text-5xl md:text-6xl lg:text-7xl font-bold tracking-tight mb-4">
              Core UI Components
            </h1>
            <p className="text-lg text-muted-foreground max-w-2xl">
              Bold Typography Design System components with WCAG AA contrast,
              sharp corners, and animated interactions.
            </p>
          </div>

          {/* Button Variants */}
          <section>
            <h2 className="text-3xl font-bold mb-8">Buttons</h2>
            
            <div className="space-y-8">
              {/* Primary Buttons */}
              <div>
                <h3 className="text-xl font-semibold mb-4 text-muted-foreground uppercase tracking-wider">
                  Primary (Text with Animated Underline)
                </h3>
                <div className="flex flex-wrap gap-4">
                  <Button variant="primary" size="sm">
                    Small Button
                  </Button>
                  <Button variant="primary" size="default">
                    Default Button
                  </Button>
                  <Button variant="primary" size="lg">
                    Large Button
                  </Button>
                  <Button variant="primary" disabled>
                    Disabled Button
                  </Button>
                </div>
              </div>

              {/* Secondary Buttons */}
              <div>
                <h3 className="text-xl font-semibold mb-4 text-muted-foreground uppercase tracking-wider">
                  Secondary (Border with Inversion on Hover)
                </h3>
                <div className="flex flex-wrap gap-4">
                  <Button variant="secondary" size="sm">
                    Small Button
                  </Button>
                  <Button variant="secondary" size="default">
                    Default Button
                  </Button>
                  <Button variant="secondary" size="lg">
                    Large Button
                  </Button>
                  <Button variant="secondary" disabled>
                    Disabled Button
                  </Button>
                </div>
              </div>

              {/* Ghost Buttons */}
              <div>
                <h3 className="text-xl font-semibold mb-4 text-muted-foreground uppercase tracking-wider">
                  Ghost (No Border, Underline on Hover)
                </h3>
                <div className="flex flex-wrap gap-4">
                  <Button variant="ghost" size="sm">
                    Small Button
                  </Button>
                  <Button variant="ghost" size="default">
                    Default Button
                  </Button>
                  <Button variant="ghost" size="lg">
                    Large Button
                  </Button>
                  <Button variant="ghost" disabled>
                    Disabled Button
                  </Button>
                </div>
              </div>
            </div>
          </section>

          {/* Input Fields */}
          <section>
            <h2 className="text-3xl font-bold mb-8">Input Fields</h2>
            
            <div className="space-y-6 max-w-md">
              <Input
                label="Default Input"
                placeholder="Enter text here..."
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
              />
              
              <Input
                label="With Value"
                placeholder="Placeholder text"
                defaultValue="Sample input value"
              />
              
              <Input
                label="Disabled Input"
                placeholder="Cannot edit"
                disabled
                defaultValue="Disabled state"
              />
              
              <Input
                label="Error State"
                placeholder="Invalid input"
                error="This field is required"
                defaultValue="Invalid value"
              />
              
              <Input
                placeholder="No label input"
              />
            </div>
          </section>

          {/* Container Variants */}
          <section>
            <h2 className="text-3xl font-bold mb-8">Containers</h2>
            
            <div className="space-y-8">
              <div>
                <h3 className="text-xl font-semibold mb-4 text-muted-foreground uppercase tracking-wider">
                  Default Container (max-w-5xl)
                </h3>
                <Container className="bg-card border border-border p-8">
                  <p className="text-base">
                    This is the default container with max-width of 1200px (max-w-5xl).
                    It has responsive padding: 24px on mobile, 48px on tablet, and 64px on desktop.
                  </p>
                </Container>
              </div>
              
              <div>
                <h3 className="text-xl font-semibold mb-4 text-muted-foreground uppercase tracking-wider">
                  Chat Container (max-w-3xl)
                </h3>
                <Container variant="chat" className="bg-card border border-border p-8">
                  <p className="text-base">
                    This is the chat container with max-width of 768px (max-w-3xl).
                    Optimized for conversation interfaces with narrower content width.
                  </p>
                </Container>
              </div>
            </div>
          </section>

          {/* Accessibility Features */}
          <section>
            <h2 className="text-3xl font-bold mb-8">Accessibility Features</h2>
            
            <div className="space-y-4 max-w-2xl">
              <div className="bg-card border border-border p-6">
                <h3 className="text-lg font-semibold mb-2">WCAG AA Contrast</h3>
                <p className="text-muted-foreground">
                  Foreground on background: 18.1:1 contrast ratio
                </p>
              </div>
              
              <div className="bg-card border border-border p-6">
                <h3 className="text-lg font-semibold mb-2">Focus States</h3>
                <p className="text-muted-foreground mb-4">
                  All interactive elements have 2px accent ring with 2px offset
                </p>
                <Button variant="primary">Tab to focus me</Button>
              </div>
              
              <div className="bg-card border border-border p-6">
                <h3 className="text-lg font-semibold mb-2">Touch Targets</h3>
                <p className="text-muted-foreground">
                  Minimum 44x44px touch targets on all buttons
                </p>
              </div>
              
              <div className="bg-card border border-border p-6">
                <h3 className="text-lg font-semibold mb-2">Keyboard Navigation</h3>
                <p className="text-muted-foreground">
                  Full keyboard support with proper ARIA labels
                </p>
              </div>
            </div>
          </section>

          {/* Design System Principles */}
          <section>
            <h2 className="text-3xl font-bold mb-8">Design System Principles</h2>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="bg-card border border-border p-6">
                <h3 className="text-lg font-semibold mb-2">Sharp Corners</h3>
                <p className="text-muted-foreground">
                  0px border-radius on all components
                </p>
              </div>
              
              <div className="bg-card border border-border p-6">
                <h3 className="text-lg font-semibold mb-2">Accent Color</h3>
                <p className="text-muted-foreground">
                  Vermillion (#FF3D00) for interactive states
                </p>
              </div>
              
              <div className="bg-card border border-border p-6">
                <h3 className="text-lg font-semibold mb-2">Transitions</h3>
                <p className="text-muted-foreground">
                  150ms with cubic-bezier(0.25, 0, 0, 1)
                </p>
              </div>
              
              <div className="bg-card border border-border p-6">
                <h3 className="text-lg font-semibold mb-2">Typography</h3>
                <p className="text-muted-foreground">
                  Inter Tight for headlines, clean and geometric
                </p>
              </div>
            </div>
          </section>
        </div>
      </Container>
    </div>
  );
};
