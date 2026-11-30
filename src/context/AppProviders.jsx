/* Empile tous les contextes. L'ordre compte : un contexte peut utiliser
   ceux qui sont AU-DESSUS de lui (ex. Auth utilise Logs pour journaliser). */
import { UIProvider } from './UIContext';
import { LogProvider } from './LogContext';
import { AuthProvider } from './AuthContext';
import { AirProvider } from './AirContext';
import { ShopProvider } from './ShopContext';
import { ChatProvider } from './ChatContext';

export default function AppProviders({ children }) {
  return (
    <UIProvider>
      <LogProvider>
        <AuthProvider>
          <AirProvider>
            <ShopProvider>
              <ChatProvider>{children}</ChatProvider>
            </ShopProvider>
          </AirProvider>
        </AuthProvider>
      </LogProvider>
    </UIProvider>
  );
}
