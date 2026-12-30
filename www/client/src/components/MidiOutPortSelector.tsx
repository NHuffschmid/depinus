import React, { useState } from 'react';
import { useTranslation } from "react-i18next";
import SettingsRow from './SettingsRow';
import useDepinusWebSocket, { DepinusInfoMessage } from '../custom-hooks/useDepinusWebsocket';

const MidiOutPortSelector: React.FC = () => {
	const { t } = useTranslation();
	const [availableMidiOutPorts, setAvailableMidiOutPorts] = useState<string[]>([]);
	const [selectedPort, setSelectedPort] = useState<string>('');

	const webSocket = useDepinusWebSocket({
		name: 'MidiOutPortSelector',
		onInfoMessage: (message: DepinusInfoMessage) => {
			if (message.infoType === 'midiPorts') {
				setAvailableMidiOutPorts(message.availableMidiOutPorts);
				if (message.selectedMidiOutPort !== null) {
					setSelectedPort(message.selectedMidiOutPort);
				}
			}
		}
	});

	const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
		setSelectedPort(e.target.value);
		webSocket.sendSettingsCommand('selectedMidiOutPort', e.target.value);
	};

	return (
		<SettingsRow label={t('MIDI Out')} htmlFor="midi-out-select">
			<select
				id="midi-out-select"
				value={selectedPort}
				onChange={handleChange}
			>
				{availableMidiOutPorts.map(opt => (
					<option key={opt} value={opt}>{opt}</option>
				))}
			</select>
		</SettingsRow>
	);
}

export default MidiOutPortSelector;
