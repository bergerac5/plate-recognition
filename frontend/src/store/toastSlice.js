import { createSlice } from "@reduxjs/toolkit";

const toastSlice = createSlice({
  name: "toast",
  initialState: null,
  reducers: {
    showToast: {
      reducer: (_state, action) => action.payload,
      prepare: (type, message) => ({ payload: { type, message } }),
    },
    dismissToast: () => null,
  },
});

export const { showToast, dismissToast } = toastSlice.actions;
export default toastSlice.reducer;