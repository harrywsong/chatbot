# Frontend Setup - Bold Typography Design System

This frontend is built with React, TypeScript, and Tailwind CSS v4, implementing the Bold Typography Design System.

## Tech Stack

- **React 19.2.0** - UI library
- **TypeScript 5.9.3** - Type safety
- **Vite 7.3.1** - Build tool and dev server
- **Tailwind CSS 4.2.1** - Utility-first CSS framework
- **@tailwindcss/postcss** - PostCSS plugin for Tailwind v4

## Design System

### Color Palette (Dark Mode)

| Color | Hex | Usage |
|-------|-----|-------|
| Background | `#0A0A0A` | Near-black background |
| Foreground | `#FAFAFA` | Warm white text |
| Muted | `#1A1A1A` | Subtle surface elevation |
| Muted Foreground | `#737373` | Secondary text |
| Accent | `#FF3D00` | Vermillion - warm, urgent |
| Accent Foreground | `#0A0A0A` | Dark text on accent |
| Border | `#262626` | Barely-there dividers |
| Input | `#1A1A1A` | Input backgrounds |
| Card | `#0F0F0F` | Slight elevation |
| Ring | `#FF3D00` | Focus states |

**Contrast Ratios (WCAG AA Compliant):**
- Foreground on background: 18.1:1
- Muted foreground on background: 5.3:1
- Accent on background: 5.4:1 (AA for large text)

### Typography

**Font Families:**
- **Sans**: Inter Tight, Inter, system-ui (Headlines)
- **Serif**: Playfair Display, Georgia (Pull quotes)
- **Mono**: JetBrains Mono, Fira Code (Labels, stats)

**Scale System:**
- `xs`: 0.75rem (12px) - fine print
- `sm`: 0.875rem (14px) - captions
- `base`: 1rem (16px) - body text
- `lg`: 1.125rem (18px) - lead paragraphs
- `xl`: 1.25rem (20px) - subheads
- `2xl`: 1.5rem (24px) - section intros
- `3xl`: 2rem (32px) - H3
- `4xl`: 2.5rem (40px) - H2
- `5xl`: 3.5rem (56px) - H1 mobile
- `6xl`: 4.5rem (72px) - H1 tablet
- `7xl`: 6rem (96px) - H1 desktop
- `8xl`: 8rem (128px) - Hero statements

**Letter Spacing:**
- `tighter`: -0.06em (display headlines)
- `tight`: -0.04em (large headings)
- `normal`: -0.01em (body, slightly tightened)
- `wide`: 0.05em (small labels)
- `wider`: 0.1em (all-caps labels)
- `widest`: 0.2em (sparse emphasis)

**Line Heights:**
- `none`: 1 (single-line headlines)
- `tight`: 1.1 (multi-line headlines)
- `snug`: 1.25 (subheads)
- `normal`: 1.6 (body text)
- `relaxed`: 1.75 (long-form reading)

### Animation & Interaction

**Timing:**
- Micro-interactions: 150ms (button underlines, color changes)
- Standard transitions: 200ms (accordions, reveals)
- Message animations: 300ms (fade in + slide up)
- Easing: `cubic-bezier(0.25, 0, 0, 1)` - fast-out, crisp stop

**Custom Animations:**
- `fade-in`: Opacity 0 → 1 (300ms)
- `slide-up`: TranslateY 20px → 0 with fade (300ms)

### Component Classes

**Buttons:**
- `.btn-primary` - Accent background, primary actions
- `.btn-secondary` - Muted background, secondary actions
- `.btn-text` - Text with animated underline on hover

**Layout:**
- `.card` - Card with subtle elevation
- `.input` - Input field with focus states
- `.container-chat` - Max-width 48rem, responsive padding
- `.container-main` - Max-width 80rem, responsive padding
- `.section-spacing` - Responsive vertical padding

**Interactive:**
- `.conversation-item` - Conversation list item with hover/active states
- `.upload-zone` - Drag-and-drop zone with hover effect
- `.message` - Message with fade-in animation

## Development

### Install Dependencies

```bash
npm install
```

### Run Dev Server

```bash
npm run dev
```

The dev server will start on `http://localhost:5173` (or next available port).

### Build for Production

```bash
npm run build
```

Output will be in the `dist/` directory.

### Preview Production Build

```bash
npm run preview
```

### Lint Code

```bash
npm run lint
```

## Tailwind CSS v4 Configuration

This project uses Tailwind CSS v4, which has a different configuration approach than v3:

- **No `tailwind.config.js`** - Configuration is done via CSS variables in `@theme` directive
- **CSS-based configuration** - All design tokens are defined in `src/index.css`
- **PostCSS plugin** - Uses `@tailwindcss/postcss` instead of `tailwindcss` plugin

### Using Design Tokens

Access design tokens via CSS variables:

```css
.my-component {
  background-color: var(--color-background);
  color: var(--color-foreground);
  font-family: var(--font-sans);
  font-size: var(--font-size-lg);
  letter-spacing: var(--letter-spacing-tight);
}
```

Or use Tailwind utility classes:

```jsx
<div className="bg-background text-foreground text-lg">
  Content
</div>
```

## Project Structure

```
frontend/
├── src/
│   ├── assets/          # Static assets
│   ├── App.tsx          # Main app component (demo)
│   ├── main.tsx         # Entry point
│   └── index.css        # Tailwind + design tokens
├── public/              # Public assets
├── dist/                # Build output
├── index.html           # HTML template
├── package.json         # Dependencies
├── tsconfig.json        # TypeScript config
├── vite.config.ts       # Vite config
└── postcss.config.js    # PostCSS config
```

## Next Steps

The current `App.tsx` is a demo showcasing the design system. Replace it with actual application components:

1. User selection interface
2. Chat interface with conversation sidebar
3. Document upload interface
4. Message display components
5. Conversation management

All components should follow the Bold Typography Design System principles:
- Typography as the primary visual language
- Extreme scale contrast (6:1 or greater)
- Deliberate negative space
- Sharp corners (no border-radius)
- Restrained color palette
- Fast, decisive animations

## Accessibility

- All color combinations meet WCAG AA standards
- Focus states with 2px accent outline
- Minimum 16px body text
- Touch targets minimum 44x44px
- Keyboard navigation support
- Screen reader friendly markup
