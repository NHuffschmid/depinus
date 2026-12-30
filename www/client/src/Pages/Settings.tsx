import React from 'react';
import { useTranslation } from 'react-i18next';
import { useCookies } from 'react-cookie';
import { useSearchParams } from 'react-router-dom';
import Tabs from '@mui/material/Tabs';
import Tab from '@mui/material/Tab';
import LanguageSelector from "../components/LanguageSelector";
import ColorSelector from "../components/ColorSelector";
import CircleOfFifthsSelector from "../components/CircleOfFifthsSelector";
import MidiOutPortSelector from "../components/MidiOutPortSelector";
import MidiInPortSelector from '../components/MidiInPortSelector';
import DynamicsController from "../components/DynamicsController";
import TempoController from "../components/TempoController";
import TranspositionController from "../components/TranspositionController";
import KeyLabelToggle from "../components/KeyLabelToggle";
import NegativeFeedbackSettings from "../components/NegativeFeedbackSettings";

const Settings: React.FC = () => {
	const { t } = useTranslation();
	const [cookies, setCookie] = useCookies(['color', 'settingsTab']);
	const [searchParams, setSearchParams] = useSearchParams();

	const tabs = [
		{
			id: 'playback',
			label: t('Playback'),
			content: <><TempoController /><TranspositionController /><DynamicsController /></>
		},
		{
			id: 'practice',
			label: t('Practice'),
			content: <NegativeFeedbackSettings />
		},
		{
			id: 'appearance',
			label: t('Appearance'),
			content: <><ColorSelector /><CircleOfFifthsSelector /><KeyLabelToggle /><LanguageSelector /></>
		},
		{
			id: 'midi',
			label: 'MIDI',
			content: <><MidiInPortSelector /><MidiOutPortSelector /></>
		}
	];

	// the URL wins over the cookie, which restores the tab when navigating back via the menu
	const requestedTab = searchParams.get('tab') ?? cookies.settingsTab;
	const activeTab = tabs.some((tab) => tab.id === requestedTab) ? requestedTab : tabs[0].id;

	const selectTab = (_: React.SyntheticEvent, id: string) => {
		setCookie('settingsTab', id, { path: '/', maxAge: 31536000 });
		setSearchParams({ tab: id }, { replace: true });
	};

	return (
		<div style={{ width: '100%', maxWidth: '32rem', margin: '0 auto' }}>
			<Tabs
				value={activeTab}
				onChange={selectTab}
				variant="fullWidth"
				textColor="inherit"
				TabIndicatorProps={{ style: { backgroundColor: cookies.color ?? '#4a90d9' } }}
			>
				{tabs.map((tab) => (
					<Tab
						key={tab.id}
						value={tab.id}
						label={tab.label}
						id={`settings-tab-${tab.id}`}
						aria-controls={`settings-panel-${tab.id}`}
						sx={{ minWidth: 0, paddingX: 0.5, fontFamily: 'inherit', textTransform: 'none' }}
					/>
				))}
			</Tabs>
			{/* all panels stay mounted to keep their state and WebSocket connections */}
			{tabs.map((tab) => (
				<div
					key={tab.id}
					role="tabpanel"
					id={`settings-panel-${tab.id}`}
					aria-labelledby={`settings-tab-${tab.id}`}
					hidden={tab.id !== activeTab}
				>
					<div className='settingsPanel'>{tab.content}</div>
				</div>
			))}
		</div>
	);
}

export default Settings;
