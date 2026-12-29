import React, { useState } from 'react';
import { useTranslation } from "react-i18next";
import SettingsRow from './SettingsRow';
import useDepinusWebSocket, { DepinusInfoMessage } from '../custom-hooks/useDepinusWebsocket';

const MidiInPortSelector: React.FC = () => {
	const { t } = useTranslation();
	const [availableMidiInPorts, setAvailableMidiInPorts] = useState<string[]>([]);
	const [selectedPort, setSelectedPort] = useState<string>('');

	const webSocket = useDepinusWebSocket({
		name: 'MidiInPortSelector',
		onInfoMessage: (message: DepinusInfoMessage) => {
			if (message.infoType === 'midiPorts') {
				setAvailableMidiInPorts(message.availableMidiInPorts);
				if (message.selectedMidiInPort !== null) {
					setSelectedPort(message.selectedMidiInPort);
				}
			}
		}
	});

	const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
		setSelectedPort(e.target.value);
		webSocket.sendSettingsCommand('selectedMidiInPort', e.target.value);
	};

	return (
		<SettingsRow label={t('MIDI In')} htmlFor="midi-in-select">
			<select
				id="midi-in-select"
				value={selectedPort}
				onChange={handleChange}
			>
				{availableMidiInPorts.map(opt => (
					<option key={opt} value={opt}>{opt}</option>
				))}
			</select>
		</SettingsRow>
	);
}

export default MidiInPortSelector;
