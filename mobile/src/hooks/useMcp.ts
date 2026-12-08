import { useState, useCallback, useEffect } from "react";
import TcpGateway from "../services/TcpGateway";

export interface UseMcpReturn {
	connected: boolean;
	connecting: boolean;
	error: string | null;
	tempo: number;
	playing: boolean;
	connect: () => Promise<void>;
	disconnect: () => void;
	play: (bpm?: number) => Promise<void>;
	stop: () => Promise<void>;
	setTempo: (bpm: number) => Promise<void>;
	togglePlay: () => Promise<void>;
	setPluginParam: (pluginName: string, paramName: string, value: number) => Promise<void>;
	masterVolume: number;
	setMasterVolume: (volume: number) => Promise<void>;
}

export function useMcp(): UseMcpReturn {
	const [connected, setConnected] = useState(false);
	const [connecting, setConnecting] = useState(false);
	const [error, setError] = useState<string | null>(null);
	const [tempo, setTempoState] = useState(145);
	const [playing, setPlaying] = useState(false);
	const [masterVolume, setMasterVolumeState] = useState(1);


	useEffect(() => {
		TcpGateway.onStateUpdate = (state: any) => {
			if (state.playing !== undefined) {
				setPlaying(state.playing);
			}
			if (state.bpm !== undefined) {
				setTempoState(state.bpm);
			}
			if (state.masterVolume !== undefined) {
				setMasterVolumeState(state.masterVolume);
			}
		};
		return () => {
			TcpGateway.onStateUpdate = undefined;
		};
	}, []);

	const connect = useCallback(async () => {
		setConnecting(true);
		setError(null);
		try {
			await TcpGateway.connect();
			setConnected(true);
		} catch (err: unknown) {
			const msg = err instanceof Error ? err.message : String(err);
			setError(`Connection failed: ${msg}`);
			setConnected(false);
		} finally {
			setConnecting(false);
		}
	}, []);

	const disconnect = useCallback(() => {
		TcpGateway.disconnect();
		setConnected(false);
		setPlaying(false);
	}, []);

	const transport = useCallback(async (play: boolean, bpm: number) => {
		if (!TcpGateway.connected) {
			return;
		}
		await TcpGateway.sendRequest("superdaw_transport_control", {
			playing: play,
			bpm,
		});
	}, []);

	const play = useCallback(
		async (bpm?: number) => {
			const targetBpm = bpm ?? tempo;
			await transport(true, targetBpm);
			setPlaying(true);
		},
		[tempo, transport],
	);

	const stop = useCallback(async () => {
		await transport(false, tempo);
		setPlaying(false);
	}, [tempo, transport]);

	const togglePlay = useCallback(async () => {
		if (playing) {
			await stop();
		} else {
			await play();
		}
	}, [playing, play, stop]);

	const setTempo = useCallback(
		async (bpm: number) => {
			setTempoState(bpm);
			if (playing) {
				await transport(true, bpm);
			}
		},
		[playing, transport],
	);

	const setPluginParam = useCallback(
		async (pluginName: string, paramName: string, value: number) => {
			if (!TcpGateway.connected) return;
			await TcpGateway.sendRequest("superdaw_set_plugin_parameter", {
				daw: "ableton",
				track_id: "0",
				plugin_name: pluginName,
				parameter_name: paramName,
				value,
			});
		},
		[],
	);

	// Master volume rides the backend's real superdaw_set_mixer tool with the
	// reserved "master" track id (the Go handler routes it to the DAW master
	// fader). Optimistic local update first — the gateway round-trip confirms.
	const setMasterVolume = useCallback(async (volume: number) => {
		setMasterVolumeState(volume);
		if (!TcpGateway.connected) return;
		await TcpGateway.sendRequest("superdaw_set_mixer", {
			daw: "ableton",
			track_id: "master",
			volume,
		});
	}, []);

	return {
		connected,
		connecting,
		error,
		tempo,
		playing,
		connect,
		disconnect,
		play,
		stop,
		setTempo,
		togglePlay,
		setPluginParam,
		masterVolume,
		setMasterVolume,
	};
}
