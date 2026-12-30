import React from 'react';

export interface SettingsRowProps {
	label: string;
	htmlFor?: string;
	children: React.ReactNode;
}

const SettingsRow: React.FC<SettingsRowProps> = ({ label, htmlFor, children }) => (
	<div className='settingsRow'>
		<label htmlFor={htmlFor}>{label}:</label>
		<div className='settingsRow-control'>{children}</div>
	</div>
);

export default SettingsRow;
