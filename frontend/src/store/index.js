import { configureStore } from "@reduxjs/toolkit";
import edit from "./editSlice";
import data from "./dataSlice";
import scan from "./scanSlice";
import toast from "./toastSlice";

export const store = configureStore({ reducer: { scan, data, edit, toast } });