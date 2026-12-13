import { configureStore } from '@reduxjs/toolkit';
import { metricsApi } from '../services/metrics';
import userReducer from './slices/userSlice';
import loanReducer from './slices/loanSlice';

export const store = configureStore({
  reducer: {
    users: userReducer,
    loans: loanReducer,
    [metricsApi.reducerPath]: metricsApi.reducer,
  },
  middleware: (defaults) => defaults().concat(metricsApi.middleware),
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;
