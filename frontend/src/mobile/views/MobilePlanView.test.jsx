import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import MobilePlanView from './MobilePlanView';

// Mock the routes API so tests don't hit the network
vi.mock('../../api/routesApi', () => ({
    fetchRoutes: vi.fn().mockResolvedValue([]),
}));

const showNotification = vi.fn();

describe('MobilePlanView', () => {
    beforeEach(() => {
        showNotification.mockClear();
    });

    it('renders From and To inputs', () => {
        render(<MobilePlanView showNotification={showNotification} />);
        expect(screen.getByPlaceholderText('From')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('To')).toBeInTheDocument();
    });

    it('renders Bus and Train mode chips', () => {
        render(<MobilePlanView showNotification={showNotification} />);
        // Chip text is emoji + label in one button, so match the whole text.
        expect(screen.getByRole('button', { name: /Bus/ })).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /Train/ })).toBeInTheDocument();
    });

    it('renders the Leave Now toggle', () => {
        render(<MobilePlanView showNotification={showNotification} />);
        expect(screen.getByText(/Now/i)).toBeInTheDocument();
    });

    it('swaps From and To values when the swap button is clicked', async () => {
        render(<MobilePlanView showNotification={showNotification} />);
        const fromInput = screen.getByPlaceholderText('From');
        const toInput = screen.getByPlaceholderText('To');

        await userEvent.type(fromInput, 'Lancaster');
        await userEvent.type(toInput, 'Preston');

        fireEvent.click(screen.getByText('⇅'));

        expect(fromInput.value).toBe('Preston');
        expect(toInput.value).toBe('Lancaster');
    });

    it('shows the Search button', () => {
        render(<MobilePlanView showNotification={showNotification} />);
        expect(screen.getByRole('button', { name: /search/i })).toBeInTheDocument();
    });

    it('shows date/time pickers when Scheduled is selected', async () => {
        const { container } = render(<MobilePlanView showNotification={showNotification} />);
        // Click "Now" to flip it to "Scheduled" — then the date+time inputs
        // appear inside the .m-dir-datetime wrapper.
        fireEvent.click(screen.getByText(/Now/i));
        await waitFor(() => {
            expect(container.querySelector('input[type="date"]')).toBeInTheDocument();
            expect(container.querySelector('input[type="time"]')).toBeInTheDocument();
        });
    });
});
