// Type augmentation for @react-native-community/slider.
//
// WHY: the project's type-checker (TypeScript 5.0.4 resolved from a stale
// pnpm global) only sees a subset of SliderProps from the package's d.ts —
// `onValueChange` resolves but `onSlidingStart`/`onSlidingComplete` do not,
// despite being declared identically in the same interface (verified with
// minimal probes). The runtime package (v4.5.7) fully supports them, so this
// is a toolchain read issue, not a code issue.
//
// This declaration merge is safe in both directions: if a future TypeScript
// sees the original declarations, identical types merge without conflict; if
// it does not (today's case), the props become visible so the screens can use
// the commit-on-release semantics they were written for.
declare module "@react-native-community/slider" {
	interface SliderProps {
		onSlidingStart?: (value: number) => void;
		onSlidingComplete?: (value: number) => void;
	}
}
