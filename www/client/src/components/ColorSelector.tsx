import React, { useState } from 'react';
import Switch from 'react-switch';
import { useTranslation } from "react-i18next";
import { CirclePicker, ColorResult } from 'react-color';
import { useCookies } from 'react-cookie';
import SettingsRow from './SettingsRow';


const ColorSelector: React.FC = () => {
	const { t } = useTranslation();
	const [cookies, setCookie] = useCookies(['color', 'skrjabinMode']);
	const [blockPickerColor, setBlockPickerColor] = useState<string>(cookies.color);
	const [skrjabinMode, setSkrjabinMode] = useState<boolean>(cookies.skrjabinMode === 'true');

	const selectColor = (color: ColorResult) => {
		setCookie('color', color.hex, { path: '/', maxAge: 31536000 });
		setBlockPickerColor(color.hex);
	}

	const handleSkrjabinModeChange = (checked: boolean) => {
		setSkrjabinMode(checked);
		setCookie('skrjabinMode', String(checked), { path: '/', maxAge: 31536000 });
	}

	return (
		<React.Fragment>
			<SettingsRow label={t('Color')}>
				<CirclePicker
					color={blockPickerColor}
					onChange={(color) => {
						selectColor(color as ColorResult);
					}}
				/>
			</SettingsRow>
			<SettingsRow label={t('Skrjabin mode')} htmlFor="skrjabin-mode">
				<Switch
					checked={skrjabinMode}
					onChange={handleSkrjabinModeChange}
					onColor={blockPickerColor}
					offColor="#888"
					checkedIcon={false}
					uncheckedIcon={false}
					height={22}
					width={44}
					id="skrjabin-mode"
				/>
			</SettingsRow>
		</React.Fragment>
	);
}

export default ColorSelector;
