import { Component } from 'react';

class ErrorBoundary extends Component {
    constructor(props) {
        super(props);
        this.state = { hasError: false, error: null };
    }

    static getDerivedStateFromError(error) {
        return { hasError: true, error };
    }

    componentDidCatch(error, errorInfo) {
        console.error('ErrorBoundary caught an error:', error, errorInfo);
    }

    handleReload = () => {
        window.location.reload();
    };

    render() {
        if (this.state.hasError) {
            return (
                <div style={{
                    padding: '2rem',
                    maxWidth: '600px',
                    margin: '3rem auto',
                    fontFamily: 'system-ui, sans-serif',
                    textAlign: 'center',
                }}>
                    <h1 style={{ fontSize: '1.5rem', marginBottom: '1rem' }}>Something went wrong</h1>
                    <p style={{ marginBottom: '1rem', color: '#555' }}>
                        Sorry, an unexpected error occurred. Please try reloading the page.
                    </p>
                    {this.state.error?.message && (
                        <pre style={{
                            background: '#f5f5f5',
                            padding: '0.75rem',
                            borderRadius: '4px',
                            fontSize: '0.85rem',
                            overflow: 'auto',
                            textAlign: 'left',
                            marginBottom: '1rem',
                        }}>{this.state.error.message}</pre>
                    )}
                    <button
                        onClick={this.handleReload}
                        style={{
                            padding: '0.5rem 1.25rem',
                            fontSize: '1rem',
                            border: 'none',
                            borderRadius: '4px',
                            background: '#1976d2',
                            color: '#fff',
                            cursor: 'pointer',
                        }}
                    >
                        Reload page
                    </button>
                </div>
            );
        }
        return this.props.children;
    }
}

export default ErrorBoundary;
