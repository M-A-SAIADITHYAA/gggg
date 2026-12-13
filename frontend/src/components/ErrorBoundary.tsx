import React, { Component, ErrorInfo, ReactNode } from 'react';
import { AlertCircle, RotateCcw } from 'lucide-react';

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Uncaught error in component tree:', error, errorInfo);
  }

  public handleReset = () => {
    this.setState({ hasError: false, error: null });
  };

  public render() {
    if (this.state.hasError) {
      return (
        <div className="rounded border border-zinc-200 bg-white p-6 my-8 max-w-xl mx-auto space-y-4">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-zinc-700 flex-shrink-0 mt-0.5" />
            <div className="space-y-1">
              <h3 className="text-sm font-semibold text-zinc-900">
                Module Rendering Exception
              </h3>
              <p className="text-xs text-zinc-600 font-sans leading-relaxed">
                An unexpected state parsing error occurred while rendering this module. All system telemetry has been captured.
              </p>
              {this.state.error && (
                <div className="mt-2 rounded bg-zinc-50 border border-zinc-200 p-2 font-mono text-[11px] text-zinc-600 overflow-x-auto">
                  {this.state.error.message}
                </div>
              )}
            </div>
          </div>

          <div className="pt-2 flex justify-end">
            <button
              onClick={this.handleReset}
              className="inline-flex items-center gap-1.5 rounded border border-zinc-900 bg-zinc-900 px-3 py-1.5 text-xs font-mono font-medium text-white hover:bg-zinc-800 transition-colors"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Retry Module</span>
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
