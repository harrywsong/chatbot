# Core UI Components

These components follow the **Bold Typography Design System** principles with strict adherence to accessibility standards and visual consistency.

## Design Principles

- **Sharp Corners**: 0px border-radius on all components
- **Accent Color**: Vermillion (#FF3D00) for interactive states
- **Transitions**: 150ms with cubic-bezier(0.25, 0, 0, 1) easing
- **Contrast**: WCAG AA compliant (18.1:1 foreground/background)
- **Touch Targets**: Minimum 44x44px for all interactive elements
- **Focus States**: 2px accent ring with 2px offset

## Components

### Button

Text-focused button component with three variants.

#### Variants

**Primary** - Text-only with animated underline (no background fill)
```tsx
<Button variant="primary">Click Me</Button>
```

**Secondary** - Border with full inversion on hover
```tsx
<Button variant="secondary">Click Me</Button>
```

**Ghost** - No border, underline appears on hover
```tsx
<Button variant="ghost">Click Me</Button>
```

#### Sizes

```tsx
<Button size="sm">Small</Button>
<Button size="default">Default</Button>
<Button size="lg">Large</Button>
```

#### Props

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| variant | 'primary' \| 'secondary' \| 'ghost' | 'primary' | Button style variant |
| size | 'sm' \| 'default' \| 'lg' | 'default' | Button size |
| disabled | boolean | false | Disabled state |
| children | ReactNode | - | Button content |

#### Features

- Animated underline on primary and ghost variants
- Full color inversion on secondary hover
- Active press feedback (translate-y-1px)
- Uppercase text with wide tracking (0.1em)
- Proper ARIA attributes
- Keyboard navigation support

### Input

Text input component with focus states and error handling.

#### Basic Usage

```tsx
<Input placeholder="Enter text..." />
```

#### With Label

```tsx
<Input 
  label="Email Address"
  placeholder="you@example.com"
/>
```

#### With Error

```tsx
<Input 
  label="Username"
  error="This field is required"
  value={value}
  onChange={(e) => setValue(e.target.value)}
/>
```

#### Props

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| label | string | - | Optional label text |
| error | string | - | Error message to display |
| className | string | '' | Additional CSS classes |

Plus all standard HTML input attributes.

#### Features

- Sharp corners (0px radius)
- 2px accent border on focus
- Responsive height (h-12 mobile, h-14 desktop)
- 16px font size (prevents iOS zoom)
- Error state with accent color
- Proper ARIA labels
- Disabled state styling

### Container

Layout container with responsive padding and max-width constraints.

#### Variants

**Default** - Max-width 1200px (max-w-5xl)
```tsx
<Container>
  <p>Content goes here</p>
</Container>
```

**Chat** - Max-width 768px (max-w-3xl)
```tsx
<Container variant="chat">
  <p>Chat messages go here</p>
</Container>
```

#### Props

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| variant | 'default' \| 'chat' | 'default' | Container width variant |
| children | ReactNode | - | Container content |
| className | string | '' | Additional CSS classes |

#### Features

- Responsive padding: 24px mobile, 48px tablet, 64px desktop
- Centered with mx-auto
- Two width variants for different use cases
- Maintains proper spacing and alignment

## Accessibility

All components meet WCAG AA standards:

### Contrast Ratios

- Foreground on background: **18.1:1** ✓
- Muted foreground on background: **5.3:1** ✓
- Accent on background: **5.4:1** ✓ (AA for large text)

### Focus States

- 2px accent outline (#FF3D00)
- 2px offset from element
- Visible on all interactive elements
- No glow or fill change

### Touch Targets

- Minimum 44x44px on all buttons
- Adequate spacing between interactive elements
- Proper padding for comfortable interaction

### Keyboard Navigation

- Full keyboard support
- Proper tab order
- Enter/Space activation for buttons
- Focus visible indicators

### ARIA Support

- Proper ARIA labels on inputs
- Error messages with role="alert"
- Disabled states properly communicated
- Semantic HTML structure

## Usage Example

```tsx
import { Button, Input, Container } from '@/components/ui';

function MyComponent() {
  const [email, setEmail] = React.useState('');
  const [error, setError] = React.useState('');

  const handleSubmit = () => {
    if (!email) {
      setError('Email is required');
      return;
    }
    // Submit logic
  };

  return (
    <Container>
      <div className="space-y-6">
        <h1 className="text-5xl font-bold">Sign Up</h1>
        
        <Input
          label="Email Address"
          type="email"
          placeholder="you@example.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={error}
        />
        
        <div className="flex gap-4">
          <Button variant="primary" onClick={handleSubmit}>
            Submit
          </Button>
          <Button variant="ghost" onClick={() => setEmail('')}>
            Clear
          </Button>
        </div>
      </div>
    </Container>
  );
}
```

## Testing

To view all components and their variants, import and render the `ComponentDemo`:

```tsx
import { ComponentDemo } from '@/components/ui/ComponentDemo';

function App() {
  return <ComponentDemo />;
}
```

## Design System Reference

For complete design system documentation, see:
- `.kiro/specs/raspberry-pi-chatbot/design.md` - Frontend Design section
- `styleprompt.txt` - Bold Typography Design System specification
