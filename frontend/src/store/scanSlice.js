import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { scanPlate, updatePlate } from "../api/plates";
import { firstError, imageFileSchema, plateNumberSchema } from "../schemas/plate";
import { showToast } from "./toastSlice";

// Note: File objects are not serializable, so they never go into the store.
// The thunk receives the file, and the store keeps only the preview URL string.
export const scanFile = createAsyncThunk(
  "scan/scanFile",
  async (file, { dispatch, getState, rejectWithValue }) => {
    const check = imageFileSchema.safeParse(file);
    if (!check.success) {
      const message = firstError(check);
      dispatch(showToast("error", message));
      return rejectWithValue(message);
    }

    const oldUrl = getState().scan.previewUrl;
    if (oldUrl) URL.revokeObjectURL(oldUrl);
    dispatch(previewSet(URL.createObjectURL(file)));

    try {
      const scan = await scanPlate(file);
      dispatch(showToast("success", "Plate recognized"));
      return scan;
    } catch (e) {
      dispatch(showToast("error", e.message));
      return rejectWithValue(e.message);
    }
  }
);

export const savePlate = createAsyncThunk(
  "scan/savePlate",
  async (text, { dispatch, getState, rejectWithValue }) => {
    const check = plateNumberSchema.safeParse(text);
    if (!check.success) {
      const message = firstError(check);
      dispatch(showToast("error", message));
      return rejectWithValue(message);
    }
    try {
      const updated = await updatePlate(getState().scan.scan.id, check.data);
      dispatch(showToast("success", "Correction saved"));
      return updated;
    } catch (e) {
      dispatch(showToast("error", e.message));
      return rejectWithValue(e.message);
    }
  }
);

export const resetScan = () => (dispatch, getState) => {
  const url = getState().scan.previewUrl;
  if (url) URL.revokeObjectURL(url);
  dispatch(cleared());
};

const initialState = {
  previewUrl: null,
  scan: null,
  status: "idle", // idle | scanning | ready | error
  saving: false,
};

const scanSlice = createSlice({
  name: "scan",
  initialState,
  reducers: {
    previewSet(state, action) {
      state.previewUrl = action.payload;
    },
    cleared: () => initialState,
  },
  extraReducers: (builder) => {
    builder
      .addCase(scanFile.pending, (state) => {
        state.status = "scanning";
        state.scan = null;
      })
      .addCase(scanFile.fulfilled, (state, action) => {
        state.status = "ready";
        state.scan = action.payload;
      })
      .addCase(scanFile.rejected, (state) => {
        state.status = "error";
      })
      .addCase(savePlate.pending, (state) => {
        state.saving = true;
      })
      .addCase(savePlate.fulfilled, (state, action) => {
        state.saving = false;
        state.scan = action.payload;
      })
      .addCase(savePlate.rejected, (state) => {
        state.saving = false;
      });
  },
});

export const { previewSet, cleared } = scanSlice.actions;
export default scanSlice.reducer;