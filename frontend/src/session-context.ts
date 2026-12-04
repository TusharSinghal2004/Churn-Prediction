import { createContext, useContext } from 'react';

export interface Store { id: number; platform: string; shop_domain: string; is_demo: boolean }
export interface Session { storeId: number | null; selectStore: (id: number) => void; stores: Store[] }
export const SessionContext = createContext<Session>({ storeId: null, selectStore: () => {}, stores: [] });
export const useSession = () => useContext(SessionContext);
